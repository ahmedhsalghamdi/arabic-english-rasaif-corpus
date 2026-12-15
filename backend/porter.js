// Porter stemmer (Martin Porter, 1980) — shared by the Worker and the import tool,
// so the index and the query are stemmed identically.
const step2list = {ational:'ate',tional:'tion',enci:'ence',anci:'ance',izer:'ize',bli:'ble',alli:'al',entli:'ent',eli:'e',ousli:'ous',
  ization:'ize',ation:'ate',ator:'ate',alism:'al',iveness:'ive',fulness:'ful',ousness:'ous',aliti:'al',iviti:'ive',biliti:'ble',logi:'log'};
const step3list = {icate:'ic',ative:'',alize:'al',iciti:'ic',ical:'ic',ful:'',ness:''};
const c='[^aeiou]', v='[aeiouy]', C=c+'[^aeiouy]*', V=v+'[aeiou]*';
const mgr0=new RegExp('^('+C+')?'+V+C), meq1=new RegExp('^('+C+')?'+V+C+'('+V+')?$'),
      mgr1=new RegExp('^('+C+')?'+V+C+V+C), s_v=new RegExp('^('+C+')?'+v);

export function stem(w){
  if (w.length < 3) return w;
  let stem, suffix, re, re2, re3, re4;
  const firstch = w[0];
  if (firstch === 'y') w = 'Y' + w.slice(1);
  re=/^(.+?)(ss|i)es$/; re2=/^(.+?)([^s])s$/;
  if (re.test(w)) w=w.replace(re,'$1$2'); else if (re2.test(w)) w=w.replace(re2,'$1$2');
  re=/^(.+?)eed$/; re2=/^(.+?)(ed|ing)$/;
  if (re.test(w)) { const fp=re.exec(w); if (mgr0.test(fp[1])) w=w.replace(/.$/,''); }
  else if (re2.test(w)) { const fp=re2.exec(w); stem=fp[1];
    if (s_v.test(stem)) { w=stem; re2=/(at|bl|iz)$/; re3=new RegExp('([^aeiouylsz])\\1$'); re4=new RegExp('^'+C+v+'[^aeiouwxy]$');
      if (re2.test(w)) w+='e'; else if (re3.test(w)) w=w.replace(/.$/,''); else if (re4.test(w)) w+='e'; } }
  re=/^(.+?)y$/; if (re.test(w)) { const fp=re.exec(w); stem=fp[1]; if (s_v.test(stem)) w=stem+'i'; }
  re=/^(.+?)(ational|tional|enci|anci|izer|bli|alli|entli|eli|ousli|ization|ation|ator|alism|iveness|fulness|ousness|aliti|iviti|biliti|logi)$/;
  if (re.test(w)) { const fp=re.exec(w); stem=fp[1]; suffix=fp[2]; if (mgr0.test(stem)) w=stem+step2list[suffix]; }
  re=/^(.+?)(icate|ative|alize|iciti|ical|ful|ness)$/;
  if (re.test(w)) { const fp=re.exec(w); stem=fp[1]; suffix=fp[2]; if (mgr0.test(stem)) w=stem+step3list[suffix]; }
  re=/^(.+?)(al|ance|ence|er|ic|able|ible|ant|ement|ment|ent|ou|ism|ate|iti|ous|ive|ize)$/; re2=/^(.+?)(s|t)(ion)$/;
  if (re.test(w)) { const fp=re.exec(w); stem=fp[1]; if (mgr1.test(stem)) w=stem; }
  else if (re2.test(w)) { const fp=re2.exec(w); stem=fp[1]+fp[2]; if (mgr1.test(stem)) w=stem; }
  re=/^(.+?)e$/;
  if (re.test(w)) { const fp=re.exec(w); stem=fp[1]; re=mgr1; re2=meq1; re3=new RegExp('^'+C+v+'[^aeiouwxy]$');
    if (re.test(stem) || (re2.test(stem) && !re3.test(stem))) w=stem; }
  re=/ll$/; if (re.test(w) && mgr1.test(w)) w=w.replace(/.$/,'');
  if (firstch === 'y') w = 'y' + w.slice(1);
  return w;
}

// Irregular forms the Porter algorithm cannot reach (kept from the site's own engine.js)
export const EN_IRREG = {ran:'run',went:'go',gone:'go',was:'be',were:'be',is:'be',are:'be',been:'be',had:'have',has:'have',did:'do',
  done:'do',said:'say',made:'make',came:'come',took:'take',taken:'take',knew:'know',known:'know',thought:'think',brought:'bring',
  found:'find',told:'tell',men:'man',women:'woman',children:'child',wrote:'write',written:'write',spoke:'speak',spoken:'speak',
  felt:'feel',kept:'keep',saw:'see',seen:'see',gave:'give',given:'give',got:'get',shown:'show',fought:'fight',sought:'seek',
  taught:'teach',bought:'buy',caught:'catch',held:'hold',led:'lead',left:'leave',lost:'lose',meant:'mean',met:'meet',paid:'pay',
  sent:'send',sat:'sit',stood:'stand',understood:'understand',won:'win',slew:'slay',slain:'slay',fled:'flee',fell:'fall',fallen:'fall',
  rose:'rise',risen:'rise',began:'begin',begun:'begin',drank:'drink',ate:'eat',eaten:'eat',chose:'choose',chosen:'choose',
  forgave:'forgive',forgiven:'forgive',swore:'swear',sworn:'swear',bore:'bear',borne:'bear',born:'bear',struck:'strike',
  wives:'wife',lives:'life',teeth:'tooth',feet:'foot',mice:'mouse',people:'person'};

export function enTokens(text){
  // one entry per whitespace token, aligned with the original text; '_' for tokens with no letters
  return String(text||'').split(/\s+/).filter(Boolean).map(t=>{
    const w=t.toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g,'').replace(/[’']s$/,'').replace(/ß/g,'ss').replace(/[æ]/g,'ae').replace(/[œ]/g,'oe').replace(/[^a-z0-9]/g,'');
    return w || '_';
  });
}
export function enStem(w){ return EN_IRREG[w] ? stem(EN_IRREG[w]) : stem(w); }
