"""Rasaif — what the corpus says about the calques catalogued in al-ʿAranjiyya.
For each English word that modern Arabic tends to calque, count the rows of the Arabic-source books where the
translator used it, how often the Arabic original holds the modern calque, and what the Arabic says instead
(lemmas over-represented in those rows, by log-likelihood)."""
import json, math, re, sqlite3, sys
LATE = {'Hazz al-Quhuf - al-Shirbini', 'Tashhidh al-Adhhan - al-Tunisi', 'Aqwam al-Masalik - Khayr al-Din al-Tunisi'}
from collections import defaultdict
sys.path.insert(0, '/home/claude/build'); from aranj_pick import PICK, XXPICK
from collections import Counter, defaultdict

DB, OUT = sys.argv[1], sys.argv[2]
c = sqlite3.connect(DB)
dirs = {s: d for s, d in c.execute('select source, dir from books')}

PRE = r'(?:[وف]?(?:[بلك]|ال|لل|بال|كال|وال)?)'
SUF = r'(?:ا|ه|ها|هم|هما|هن|كم|كما|نا|ي|ك|ات|اتي|اته|اتها|اتهم|اتنا|اتك|اتكم|ان|ين|ون|يه|يا|يها)?'
def P(*stems):   # a token regex: optional proclitics + one of the stems + optional suffix
    return re.compile(r'^' + PRE + '(?:' + '|'.join(stems) + ')' + SUF + r'$')
def V(*forms):   # exact tokens (verbs), with optional و/ف
    return re.compile(r'^[وف]?(?:' + '|'.join(forms) + r')$')

# key, English regex (over en_norm), Arabic calque (token regex over ar_norm, or a phrase regex over the whole ar_norm),
# the modern calque as written, the eloquent alternatives the book gives, the book's page
T = [
 ('role',        r'\broles?\b',                         P('دور'), 'دَوْر، لعِب دورًا', 'أثرٌ، شأنٌ، بلاءٌ، غَناءٌ، قام مقامه', 140),
 ('idea',        r'\bideas?\b',                         P('فكره','فكرت','افكار'), 'فِكرة', 'رأيٌ، معنًى، قولٌ، ظنٌّ، خطَر له', 165),
 ('impression',  r'\bimpressions?\b',                   P('انطباع'), 'انطباع', 'سبق إلى وهمي، بادئ الرأي، أول وهلة', 97),
 ('information', r'\binformation\b',                    P('معلومات','معلومه'), 'معلومات', 'الخبر، الأخبار', 106),
 ('efforts',     r'\befforts\b',                        P('جهود'), 'جُهود', 'سعيٌ، عملٌ، بلاءٌ، مساعٍ', 106),
 ('according',   r'\baccording to\b',                   P('وفق','وفقا','طبقا'), 'وَفقًا لـ', 'ذكر فلان، قال، حكى، روى، زعم، عن', 113),
 ('through',     r'\bthrough\b',                        re.compile(r'من خلال|عبر'), 'من خلال، عبر', 'الباء', 55),
 ('against',     r'\bagainst\b',                        P('ضد'), 'ضِدّ', 'على، من', 55),
 ('towards',     r'\btowards?\b',                       P('تجاه','اتجاه'), 'تُجاه', 'إلى، لـ، على', 158),
 ('only',        r'\bonly\b',                           P('فقط'), 'فقط', 'إنما، ما … إلا', 62),
 ('simply',      r'\bsimply\b',                         P('ببساطه','بساطه'), 'ببساطة', 'إنما، إلا', 96),
 ('leader',      r'\bleaders?\b',                       P('قايد','قاده','قواد'), 'قائد، قادة', 'إمامٌ، كبيرٌ، سيّدٌ، رأسٌ، أمير', 124),
 ('called',      r'\b(?:called|named)\b',               re.compile(r'\b(?:يدعي|تدعي|المدعو|المدعوه)\b'), 'يُدعى', 'يقال له', 122),
 ('seem',        r'\b(?:seems?|seemed|appears?|appeared)\b', V('يبدو','تبدو','يبدوا'), 'يبدو', 'كأنّ، أحسب، أرى، استفعل', 163),
 ('personal',    r'\bpersonal(?:ly)?\b',                P('شخصي','شخصيا','شخصيه'), 'شخصيّ، شخصيًّا', '—', 221),
 ('lifestyle',   r'\b(?:lifestyle|way of life|ways of life)\b', re.compile(r'(?:نمط|اسلوب|طريقه) (?:ال)?حيا'), 'أسلوب حياة، نمط حياة', 'العيش، العيشة، المعيشة', 119),
 ('attractive',  r'\battractive\b',                     P('جذاب','جذابه'), 'جذّاب', '—', 221),
 ('victim',      r'\bvictims?\b',                       P('ضحيه','ضحايا'), 'ضحيّة', '—', 221),
 ('conviction',  r'\b(?:conviction|convictions|convinced|convince)\b', P('قناعه','مقتنع','اقتنع'), 'قناعة، اقتنع', 'أيقن، رأى، شدّته على دينه', 220),
 ('source',      r'\bsources?\b',                       P('مصدر','مصادر'), 'مَصدر', 'أصلٌ، منشأ، مورد، ينبوع', 151),
 ('level',       r'\blevels?\b',                        P('مستوي','مستويات'), 'مُستوى', 'حالٌ، منزلةٌ، طبقة', 87),
 ('activity',    r'\bactivit(?:y|ies)\b',               P('نشاط','انشطه'), 'نشاط', 'عملٌ، شأنٌ، أمرٌ، اشتغال', 97),
 ('positive',    r'\b(?:positive|negative)(?:ly)?\b',   P('ايجابي','سلبي','ايجابيه','سلبيه','ايجابيات','سلبيات'), 'إيجابيّ، سلبيّ', 'محاسن ومساوئ، محمود ومذموم', 70),
 ('favourite',   r'\bfavou?rites?\b',                   P('مفضل','مفضله'), 'المُفضَّل', 'أحبّ … إليه', 104),
 ('ignore',      r'\bignor(?:e|ed|es|ing)\b',           P('تجاهل','يتجاهل','تتجاهل'), 'تجاهَل', 'ترك، أعرض، دَعْ', 123),
 ('support',     r'\bsupport(?:s|ed|ing)?\b',           P('دعم','يدعم','تدعم','مدعوم'), 'دَعْم، يدعم', 'نصرٌ، ظهيرٌ، بيّنةٌ، شاهدٌ، أعان', 177),
 ('additional',  r'\b(?:additional|extra)\b',           P('اضافي','اضافيه'), 'إضافيّ', 'الزيادة، زائد، مزيد', 180),
 ('early',       r'\bearly\b',                          P('مبكر','مبكره','مبكرين','مبكرا'), 'مُبكِّر', 'المتقدّمون، السلف، صدر الملّة', 177),
 ('can',         r'\b(?:can|could|cannot)\b',            re.compile(r'\b[وف]?(?:يمكن|يمكنه|يمكنك|يمكنهم|يمكنها|يمكنني|يمكننا|يمكنكم|ممكن|بامكان|بامكانه)\b'), 'يُمكن', 'الفعل بنفسه، كيف يصحّ', 169),
 ('thereis',     r'\bthere (?:is|are|was|were)\b',      V('هناك'), 'هناك', 'الخبر المقدّم: في الدار رجل', 170),
 ('usedto',      r'\bused to\b',                        P('اعتاد','اعتادوا','يعتاد','معتاد'), 'اعتاد أن', 'كان يفعل', 173),
 ('wellknown',   r'\b(?:well known|well-known|very well)\b', P('جيدا'), 'جيّدًا', 'معروف، مشهور، لقد علمت', 169),
 ('when',        r'\bwhen\b',                           V('عندما','حينما'), 'عندما', 'إذا، لمّا، حين', 158),
 ('others',      r'\bothers\b',                         P('اخرين'), 'الآخرين', 'الناس، غيره', 158),
 ('person',      r'\bperson\b',                         P('شخص','الشخص'), 'الشخص', 'مَن، الرجل، أحد', 161),
 ('fail',        r'\bfail(?:s|ed|ing|ure)?\b',          P('فشل','يفشل'), 'فشِل', 'لم يقدر، لم يستطع، ذهبت ريحهم', 149),
 ('mature',      r'\b(?:mature|maturity)\b',            P('نضج','ناضج','ناضجه'), 'نُضج، ناضج', 'رُشد، بلغ أشُدَّه', 219),
 ('wealth',      r'\bwealth\b',                         P('ثروه','ثروات'), 'ثروة', 'المال', 150),
 ('practice',    r'\bpractic(?:e|es|ed|ing)\b',         P('ممارسه','ممارسات','يمارس','تمارس','مارس'), 'مارس، ممارسة', 'العمل، الاستعمال', 111),
 ('justify',     r'\bjustif(?:y|ied|ies|ication)\b',    P('تبرير','مبرر','يبرر','برر'), 'تبرير، مبرّر', 'عذرٌ، سببٌ، تعلّل', 102),
 ('adopt',       r'\badopt(?:s|ed|ing|ion)?\b',         P('تبني','يتبني','تبنت'), 'تبنّى', 'دان به، اتّبع، قال به، تقلّد', 101),
 ('reflect',     r'\breflect(?:s|ed|ing|ion)?\b',       P('يعكس','تعكس','انعكاس','انعكس','ينعكس'), 'يعكس', 'دلّ على، أنبأ عن، ظهر', 86),
 ('feelings',    r'\bfeelings?\b',                      P('مشاعر','شعور'), 'مشاعر', 'ما يجد، الوجد، كظم', 149),
 ('challenge',   r'\bchallenges?\b',                    P('تحدي','تحديات'), 'تحدٍّ', 'الخطوب، الشدائد، المحن', 111),
# ('attitude',    r'\battitudes?\b',                     P('موقف'), 'موقف', 'حالٌ، شأنٌ، تغيّر له', 158),
 ('plan',        r'\bplan(?:s|ned|ning)?\b',            P('خطه','خطط','يخطط','تخطيط'), 'خُطّة، يخطّط', 'التدبير، الكيد، المكر، الحيلة', 131),
 # ── more of the book's entries, read as a jurist reads: each with the English that calls it up
 ('despite',     r'\b(?:despite|in spite of|notwithstanding)\b', re.compile(r'بالرغم|\bرغم\b|\bبرغم\b'), 'بالرغم من', 'على، مع، وإنْ', 54),
 ('regarding',   r'\b(?:regarding|concerning|with regard to|in relation to)\b', re.compile(r'فيما يتعلق|بخصوص|\bبشان\b'), 'فيما يتعلّق بـ، بخصوص', 'في، عن، الباء', 54),
 ('eachother',   r'\b(?:each other|one another)\b',     re.compile(r'بعض(?:هم|ها|نا|كم|هن) البعض'), 'بعضهم البعض', 'تفاعَلوا: تشاوروا، تعاونوا', 66),
 ('exception',   r'\bexception(?:al|ally|s)?\b',         P('استثنايي','استثناييه','استثناييا'), 'استثنائيّ', 'عجيب، فذّ، نسيج وحده، إلا في الأقلّ', 80),
 ('family',      r'\b(?:family members|members of (?:his|her|their|my|the|our) (?:family|household))\b', P('افراد','اعضاء'), 'أفراد الأسرة', 'أهله، أهل بيته', 82),
 #('spirit',      r'\bspirit of\b',                      P('روح'), 'روح كذا', 'العصبيّة، الهمّة، المقاصد', 84),
 ('consequently',r'\b(?:consequently|therefore|thus|hence|as a result)\b', re.compile(r'بالتالي'), 'وبالتالي', 'الفاء، لذلك، ولهذا', 101),
 ('study',       r'\bstud(?:y|ies|ied)\b',               P('دراسه','دراسات'), 'دراسة', 'النظر، البحث، التحقيق، الطلب', 102),
 ('objective',   r'\b(?:objective(?:ly)?|impartial(?:ly)?)\b', P('موضوعي','موضوعيه','موضوعيا'), 'موضوعيّ', 'منصف، يعدل، لا يحكّم هواه', 103),
 ('enjoy',       r'\benjoy(?:s|ed|ing)?\b',              P('يتمتع','تمتع','تتمتع','يتمتعون','متمتع'), 'يتمتّع بـ', 'له، اجتمع له، نعِم', 104),
 #('sorry',       r'\bsorry\b',                          P('اسف','اسفه','اسفون'), 'أنا آسف', 'معذرة، أعتذر، أسِفت', 105),
 ('lady',        r'\blad(?:y|ies)\b',                   P('سيده','سيدات'), 'السيّدة', 'امرأة، نسوة، الحُرّة', 105),
 ('extremist',   r'\b(?:extremists?|extremism|fanatic(?:s|al|ism)?)\b', P('متطرف','متطرفين','تطرف','متطرفه'), 'متطرّف', 'الغلوّ، الغلاة، المتنطّعون', 106),
 ('control',     r'\bcontrol(?:s|led|ling)?\b',          P('سيطره','يسيطر','سيطر','تسيطر'), 'السيطرة', 'مَلَك أمره، غلب، استولى', 107),
 ('professional',r'\bprofessional(?:s|ly)?\b',           P('محترف','محترفين','احترافي','احترافيه'), 'محترف', 'حاذق، بارع، متقن', 108),
 #('superficial', r'\bsuperficial(?:ly)?\b',              P('سطحي','سطحيه','سطحيا'), 'سطحيّ', 'لا يعلم إلا ظاهرها', 108),
 ('indicate',    r'\bindicat(?:e|es|ed|ing|ion|ions|or)\b', P('مؤشر','مؤشرات','يشير','تشير'), 'يشير إلى، مؤشّر', 'دلّ على، علامة، أمارة، آية', 109),
 #('field',       r'\bfields? of\b',                     re.compile(r'\b(?:ال|في |و)?(?:حقل|مجال)\b'), 'حقل، مجال', 'علم، فنّ، باب', 109),
 ('humanity',    r'\b(?:humanity|mankind|humankind)\b', P('انسانيه','بشريه'), 'الإنسانيّة، البشريّة', 'الناس، الخلق، بنو آدم', 110),
 ('lesson',      r'\blessons?\b',                       P('درس','دروس'), 'درس', 'العبرة، العظة، اعتبر', 110),
 ('healthy',     r'\bhealthy\b',                        P('صحي','صحيه'), 'صحّيّ', 'حسن، نافع، سليم، سويّ', 112),
 ('late',        r'\b(?:late|delayed|took a long time)\b', P('متاخر','متاخرا','متاخره'), 'متأخّر', 'أبطأ', 123),
 ('finish',      r'\bfinish(?:ed|es|ing)?\b',            V('انتهي','انتهوا','انتهت','ينتهي'), 'انتهى من', 'فرغ، قضى، استتمّ', 124),
 ('instructions',r'\binstructions?\b',                  P('تعليمات'), 'تعليمات', 'أمر، أوصى، عهد إليه', 154),
 #('otherwords',  r'\bin other words\b',                 re.compile(r'بعباره اخري|بكلمات اخري|بمعني اخر'), 'بعبارة أخرى', 'أي، والمعنى، يريد', 155),
 ('turnedaway',  r'\bturned away\b',                    re.compile(r'بعيدا'), 'استدار بعيدًا', 'تولّى، أعرض، انصرف', 148),
 ('main',        r'\b(?:main|principal|chief)\b',       P('رييسي','رييسيه'), 'رئيسيّ', 'الإضافة: أكابر، أكبر، رأس، أمّ', 142),
 ('actually',    r'\b(?:literally|actually|in fact|in reality)\b', re.compile(r'حرفيا|فعليا|في الحقيقه|في الواقع'), 'فعليًّا، في الحقيقة', 'القسم، لام التوكيد، إنّ', 141),
 #('worth',       r'\b(?:worth (?:mentioning|noting)|it is worth)\b', re.compile(r'جدير بالذكر|الجدير بالذكر'), 'جديرٌ بالذكر', 'اعلم، تأمّل', 142),
 ('criticism',   r'\bcritici(?:sm|sms|se|sed|ze|zed)\b', P('انتقاد','انتقادات','انتقد'), 'انتقاد', 'عاب، ذمّ، طعن، لمز', 143),
 #('causative',   r'\bmade (?:him|her|them|me|us|people) (?:laugh|cry|weep|sleep|forget|happy|sad|leave|die|go|come)\b', re.compile(r'\bجعل(?:ه|ها|هم|ني|نا) ي'), 'جعله يضحك', 'أضحكه، أبكاه، أنساه، أخرجه', 65),
 ('bepatient',   r'\bbe (?:patient|honest|truthful|content|kind|careful|grateful)\b', re.compile(r'\bكن(?:وا)? (?:صابر|صادق|راضي|حذر|شاكر)'), 'كُن صابرًا', 'اصبر، اصدق، ارضَ، اشكر', 64),
 ('duration',    r'\bfor (?:two|three|four|five|six|seven|ten|several|many|some) (?:days|nights|years|months|weeks)\b', re.compile(r'\b(?:لمده|لفتره)\b'), 'لمدّة يومين', 'الظرف: ليلتين، ثلاث ليال، أيّامًا', 52),
 ('moreadj',     r'\bmore (?:important|beautiful|difficult|merciful|severe|knowledgeable|intelligent|dangerous)\b', re.compile(r'\bاكثر (?:ال)?(?:اهميه|جمالا|صعوبه|رحمه|شده|ذكاء|خطوره)'), 'أكثر أهمّيّة', 'أهمّ، أجمل، أصعب، أرحم، أشدّ', 64),
 ('material',    r'\b(?:silk|golden|gold|silver|wooden|iron|woollen) (?:garment|ring|rings|robe|robes|vessel|vessels|cup|plate|bowl|dish|chain)\b', P('حريري','ذهبي','فضي','خشبي','حديدي','صوفي','حريريه','ذهبيه','فضيه','خشبيه'), 'خاتم ذهبيّ', 'خاتم ذهب، آنية فضّة، قدح خشب', 52),
 #('dream',       r'\bdream(?:s|ed)? of\b',              P('حلم','يحلم','احلام'), 'يحلم بـ', 'يطمع، أمنيّة، مطمع', 83),
 #('trend',       r'\btrends?\b|\bcurrents? of\b|\bschools? of thought\b', P('اتجاه','اتجاهات','تيار','تيارات'), 'اتّجاه، تيّار', 'مذهب، نهج، طريقة', 89),
 ('harmony',     r'\bharmon(?:y|ious|ize)\b|\bin tune with\b', P('تناغم','انسجام','منسجم'), 'تناغُم، انسجام', 'التوافق، الاتفاق، الموافقة', 90),
 ('personality', r'\bpersonalit(?:y|ies)\b|\bcharacter\b', P('شخصيه','شخصيات'), 'شخصيّة', 'نفس، طبع، أخلاق', 92),
 #('teachings',   r'\bteachings\b',                      P('تعاليم'), 'تعاليم', 'السنّة، الهدي، الشرع', 93),
 ('humble',      r'\b(?:humble|modest)\b',              P('متواضع','متواضعه'), 'متواضع', 'يسير، زهيد، قليل، خامل', 94),
 ('simple',      r'\bsimple\b',                         P('بسيط','بسيطه'), 'بسيط', 'يسير، سهل، ساذج', 95),

 # ── from the book's tables: calques that appear in passing in its back-translations
 #('inlightof',   r'\bin (?:the )?light of\b',            re.compile(r'في ضوء'), 'في ضوء', 'بحسب، على قدر، لِما', 179),
 ('inorderto',   r'\bin order to\b',                     re.compile(r'\b[و]?من اجل\b'), 'من أجل أن', 'لِـ، كي، ليفعل', 189),
 ('sametime',    r'\bat the same time\b',                re.compile(r'في (?:نفس الوقت|الوقت نفسه|ان واحد)'), 'في نفس الوقت', 'معًا، مع ذلك، جميعًا', 181),
 ('initiative',  r'\binitiative\b',                      P('مبادره'), 'مبادرة', 'من تلقاء نفسه، ابتداءً، بدأه', 162),
 ('hostile',     r'\bhostil(?:e|ity|ities)\b',           P('عدايي','عداييه','عداء'), 'عدائيّ، عداء', 'عداوة، يعادونه، عدوّ', 162),
 ('inthisregard',r'\bin this (?:connection|regard|respect)\b', re.compile(r'في هذا الصدد|بهذا الخصوص|في هذا الشان'), 'في هذا الصدد', 'في ذلك، فيه', 213),
 #('sideof',      r'\bon the side of\b',                   re.compile(r'الي جانب'), 'إلى جانب', 'مع، مال إلى، في حزب', 179),
]

AR_STOP = set('''و ف ب ل ك من في علي الي عن ان ما لا لم لن قد هذا ذلك هو هي هم هما كان قال ثم او ام بل حتي اذا اذ الذي التي الذين كل
بعض عند مع بين غير يا اي انما لكن كي مما ممن منه فيه عليه اليه عنه به له لها لهم هن انا نحن انت انتم كم كيف متي اين ليس
عسي سوف لو لولا الا اما اذن ذا ذو هذه تلك هولاء اولئك هنا هناك لما مثل نحو قبل بعد فوق تحت دون حين ايضا جدا كما كذلك
عض ه x _ ال يكون صار اصبح ظل'''.split())
STOPLEX = set('و ف ب ل ال _ x ك'.split())
AR_DIR_TOK = Counter(); AR_TOTAL = 0; EN_TOTAL = 0; XX_TOK = Counter(); XX_SURF = defaultdict(Counter)
rows = []
for src, ar, ar_norm, ar_lex, en, en_norm in c.execute('select source, ar, ar_norm, ar_lex, en, en_norm from pairs'):
    d = dirs.get(src, 'ar')
    rows.append((src, d, ar or '', ar_norm or '', ar_lex or '', en or '', en_norm or ''))
    if d == 'ar':
        lx = [t for t in (ar_lex or '').split() if t not in STOPLEX]
        AR_DIR_TOK.update(lx); AR_TOTAL += len([t for t in (ar_norm or '').split() if t != '_'])
        EN_TOTAL += len([t for t in (en_norm or '').split() if t != '_'])
    else:
        XX_TOK.update(t for t in (ar_lex or '').split() if t not in STOPLEX)
LEX_N = sum(AR_DIR_TOK.values())

def has_calque(rx, ar_norm):
    if rx.pattern.startswith('^'):
        return any(rx.match(t) for t in ar_norm.split())
    return bool(rx.search(ar_norm))

def ctok(rx, an):
    return sum(1 for t in an.split() if rx.match(t)) if rx.pattern.startswith('^') else len(rx.findall(an))

def g2(a, b, c_, d_):   # a: count in subset, b: count in rest; c_: subset size, d_: rest size
    e1 = c_ * (a + b) / (c_ + d_); e2 = d_ * (a + b) / (c_ + d_)
    s = 0
    if a: s += a * math.log(a / e1)
    if b: s += b * math.log(b / e2)
    return 2 * s

out = []
DRILLS = {}
HITS = {}
from aranj_senses import OLD, MOD, PREF_OLD, RANK
VER = json.load(open('/home/claude/build/aranj_verdicts.json'))
VBYID = {k: dict(zip(v['ids'], v['labels'])) for k, v in VER.items()}
ANACH = {k: set(v['ids'][i] for i in v['anach']) for k, v in VER.items()}
def clip(text, rx_list, n):
    # the sentence or clause holding the first match, widened to about n characters
    t = text.replace('\r', ' ').replace('\n', ' ')
    if len(t) <= n: return t
    pos = 0
    for rx in rx_list:
        m = rx.search(t) if rx is not None else None
        if m: pos = m.start(); break
    st = max(0, pos - n // 2); en_ = min(len(t), st + n)
    st = max(0, en_ - n)
    a = t.rfind(' ', 0, st) + 1 if st else 0; b = t.find(' ', en_); b = len(t) if b < 0 else b
    return ('… ' if a else '') + t[a:b].strip() + (' …' if b < len(t) else '')
import hashlib
def hid(src, ar): return hashlib.md5((src + '|' + ar).encode()).hexdigest()[:10]
for key, en_rx, ar_rx, calque, alts, page in T:
    erx = re.compile(en_rx)
    sub, books_hit = [], Counter()
    calq_in = calq_corpus = 0; en_hits = 0; calq_books = Counter(); calq_tok = 0; calq_in_books = Counter()
    xx_n = xx_c = 0; xx_hits = xx_ctok = 0; ar_ctok = 0; xx_sub = []; xx_books = defaultdict(lambda: [0, 0, 0])
    for src, d, ar, an, al, en, en_n in rows:
        hit = erx.search(en_n)
        if d == 'ar':
            ch = has_calque(ar_rx, an)
            if ch:
                calq_corpus += 1; calq_books[src] += 1
                calq_tok += sum(1 for t in an.split() if ar_rx.match(t)) if ar_rx.pattern.startswith('^') else len(ar_rx.findall(an))
            if hit:
                en_hits += len(erx.findall(en_n))
                sub.append((src, ar, an, al, en)); books_hit[src] += 1
                if ch: calq_in += 1; calq_in_books[src] += 1; HITS.setdefault(key, []).append({'id': hid(src, ar), 'src': src, 'ar': ar, 'en': en, 'k': ctok(ar_rx, an)})
                ar_ctok += ctok(ar_rx, an)
        elif hit:
            xx_n += 1; xx_c += has_calque(ar_rx, an)
            h, k = len(erx.findall(en_n)), ctok(ar_rx, an)
            xx_hits += h; xx_ctok += k
            xx_sub.append((src, ar, an, al, en)); xb = xx_books[src]; xb[0] += 1; xb[1] += h; xb[2] += k
    n = len(sub)
    picks = []
    for lem, shown in PICK.get(key, []):
        if lem.startswith('~'):
            rx = re.compile(lem[1:]); has = lambda s_: bool(rx.search(s_[2]))
        else:
            has = lambda s_, l=lem: l in s_[3].split()
        hit_rows = [s_ for s_ in sub if has(s_)]
        p = {'lemma': lem, 'shown': shown, 'rows': len(hit_rows), 'share': round(len(hit_rows) / n, 4) if n else 0}
        if hit_rows:
            good = [s_ for s_ in hit_rows if 6 <= len(s_[2].split()) <= 28] or hit_rows
            ex = min(good, key=lambda s_: len(s_[1]) + len(s_[4]) / 2)
            p.update({'ex_ar': ex[1][:320], 'ex_en': ex[4][:380], 'ex_src': ex[0]})
        picks.append(p)
    if not PICK.get(key) and n:
        tok_sub = Counter(t for s_ in sub for t in s_[3].split() if t not in STOPLEX); n_tok = sum(tok_sub.values()) or 1
        sc = Counter(); [sc.update(set(t for t in s_[3].split() if t not in STOPLEX)) for s_ in sub]
        auto = sorted(((g2(a, AR_DIR_TOK[l] - a, n_tok, LEX_N - n_tok), l) for l, a in tok_sub.items()
                       if sc[l] >= 3 and a / n_tok > (AR_DIR_TOK[l] - a + 1) / (LEX_N - n_tok)), reverse=True)[:12]
        for _, l in auto:
            picks.append({'lemma': l, 'shown': l, 'rows': sc[l], 'share': round(sc[l] / n, 4), 'auto': True})
    picks.sort(key=lambda p: -p['rows'])
    top = picks
    xx_top = []; xx_calque_ex = None
    if xx_sub:
        cands = [(l, sh) for l, sh in PICK.get(key, [])] + XXPICK.get(key, [])
        seen = set()
        for l, sh in cands:
            if l in seen: continue
            seen.add(l)
            if l.startswith('~'):
                rx2 = re.compile(l[1:]); hr = [s_ for s_ in xx_sub if rx2.search(s_[2])]
            else:
                hr = [s_ for s_ in xx_sub if l in s_[3].split()]
            if not hr: continue
            good = [s_ for s_ in hr if len(s_[2].split()) <= 40] or hr
            ex = min(good, key=lambda s_: len(s_[1]) + len(s_[4]) / 2)
            xx_top.append({'lemma': l, 'shown': sh, 'rows': len(hr), 'share': round(len(hr) / len(xx_sub), 4),
                           'ex_ar': ex[1][:320], 'ex_en': ex[4][:380], 'ex_src': ex[0]})
        xx_top.sort(key=lambda p: -p['rows'])
        if xx_c:   # the calque itself, with one example, when the translators used it
            hr = [s_ for s_ in xx_sub if has_calque(ar_rx, s_[2])]
            ex = min(hr, key=lambda s_: len(s_[1]) + len(s_[4]) / 2)
            xx_calque_ex = {'ex_ar': ex[1][:320], 'ex_en': ex[4][:380], 'ex_src': ex[0]}
    else: xx_calque_ex = None
    # exercises: short pairs whose Arabic says it without the calque, and holds one of the chosen equivalents
    keep = [p for p in PICK.get(key, []) if not p[0].startswith('~')]
    drill, seen_books = [], Counter()
    for s_ in sorted(sub, key=lambda s_: (len(s_[2].split()), s_[0])):
        if not (6 <= len(s_[2].split()) <= 26 and len(s_[4].split()) <= 45) or has_calque(ar_rx, s_[2]): continue
        lem = next((p for p in keep if p[0] in s_[3].split()), None)
        if keep and not lem: continue
        if seen_books[s_[0]] >= 2: continue
        seen_books[s_[0]] += 1
        drill.append({'ar': s_[1], 'en': s_[4], 'src': s_[0], 'shown': lem[1] if lem else '', 'hi': [i for i, t in enumerate(s_[3].split()) if lem and t == lem[0]]})
        if len(drill) >= 10: break
    DRILLS[key] = drill
    # the calque in the originals, read hit by hit: the modern sense (M), an older sense (O), another word (X), the modern editor's notes (E)
    vb = VBYID.get(key, {}); hs = HITS.get(key, [])
    lab = [vb.get(h['id'], 'M') for h in hs]
    ver = {c_: lab.count(c_) for c_ in 'MOXE'}
    ver['tok_m'] = sum(h['k'] for h, l in zip(hs, lab) if l == 'M')
    # late authors who mixed with Europeans or lived into the age of translation: counted apart, no authority
    ver['L'] = sum(1 for h, l in zip(hs, lab) if l == 'M' and h['src'] in LATE)
    arx_c = None if ar_rx.pattern.startswith('^') else ar_rx
    def ex_of(h):
        toks = h['ar'].split()
        if ar_rx.pattern.startswith('^'):
            nt = [re.sub(r'[^\u0621-\u064A]', '', re.sub('[إأآاٱ]', 'ا', re.sub(r'[\u064B-\u0652\u0640]', '', t_))).replace('ى', 'ي').replace('ة', 'ه').replace('ؤ', 'و').replace('ئ', 'ي') for t_ in toks]
            j = next((j for j, t_ in enumerate(nt) if ar_rx.match(t_)), 0)
            arx_h = re.compile(re.escape(toks[j])) if toks else None
        else: arx_h = None
        return {'ex_ar': clip(h['ar'], [arx_h], 260), 'ex_en': clip(h['en'], [erx], 320), 'ex_src': h['src']}
    good = lambda h: len(h['ar']) < 600
    o_h = sorted([h for h, l in zip(hs, lab) if l == 'O'], key=lambda h: (not good(h), len(h['ar'])))
    m_h = sorted([h for h, l in zip(hs, lab) if l == 'M'], key=lambda h: (h['src'] in LATE, not good(h), len(h['ar'])))
    pi = PREF_OLD.get(key)
    if pi is not None and pi < len(hs) and lab[pi] == 'O': o_h = [hs[pi]] + o_h
    ver['old_ex'] = ex_of(o_h[0]) if o_h else None
    ver['mod_ex'] = ex_of(m_h[0]) if m_h else None
    ver['m_books'] = Counter(h['src'] for h, l in zip(hs, lab) if l == 'M').most_common(4)
    ver['anach'] = [ex_of(h) for h in hs if h['id'] in ANACH.get(key, set())][:3]
    if key in OLD: ver['old_ar'], ver['old_en'] = OLD[key]
    if key in MOD: ver['mod_ar'], ver['mod_en'] = MOD[key]
    calq_in_true = ver['M']
    out.append({'key': key, 'en_rx': en_rx, 'calque': calque, 'alts': alts, 'page': page,
                'rows': n, 'en_hits': en_hits, 'en_pm': round(en_hits / EN_TOTAL * 1e6, 1),
                'rank': RANK.index(key) + 1 if key in RANK else 999, 'calque_rows': calq_in_true, 'calque_share': round(calq_in_true / n, 4) if n else None, 'calque_rows_form': calq_in, 'ver': ver,
                'calque_rows_corpus': calq_corpus, 'calque_pm': round(calq_tok / AR_TOTAL * 1e6, 1), 'calque_books': calq_books.most_common(4), 'calque_in_books': calq_in_books.most_common(4),
                'xx_rows': xx_n, 'xx_calque': xx_c, 'xx_hits': xx_hits, 'xx_calque_tok': xx_ctok, 'calque_tok_in': ver['tok_m'] if key in VBYID else ar_ctok, 'calque_tok_form': ar_ctok,
                'books': len(books_hit), 'top': top, 'xx_top': xx_top, 'xx_calque_ex': xx_calque_ex, 'xx_books': {k: v for k, v in xx_books.items()}})
    if 0: print(key, 'corpus', calq_corpus, round(calq_tok / AR_TOTAL * 1e6, 1), calq_books.most_common(3))
    print(f"{key:12} per100 ar={(ar_ctok/en_hits*100 if en_hits else 0):5.1f} xx={(xx_ctok/xx_hits*100 if xx_hits else 0):5.1f} ({xx_hits}) n={n:6} calque_in={calq_in:4} ({(calq_in/n*100 if n else 0):5.1f}%)  xx={xx_c}/{xx_n}  top: " +
          ' '.join(f"{t['shown']}:{t['rows']}" for t in top))

W = json.load(open('/home/claude/build/aranj_words.json'))
for it in out: it['word'] = W.get(it['key'], it['key'])
json.dump(DRILLS, open(OUT.replace('aranj-stats.json', 'aranj-drills.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
json.dump({'ar_words': AR_TOTAL, 'en_words': EN_TOTAL, 'items': out}, open(OUT, 'w'), ensure_ascii=False)
json.dump(HITS, open('/home/claude/build/calque_hits.json', 'w'), ensure_ascii=False, indent=0)
