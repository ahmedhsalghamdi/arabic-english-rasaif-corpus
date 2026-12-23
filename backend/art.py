"""Rasaif — draws the site's fixed Arabic text in the purchased font as vector outlines.

The font file itself never leaves this machine: each string is shaped here (stylistic sets, kashida)
and written out as one finished drawing, the way a calligrapher's title is printed as an image.
Usage: python3 -I art.py <out_dir>   →  <out_dir>/art.json  (key → <svg>)  and  <out_dir>/art_inline.json
"""
import json, os, re, subprocess, sys
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONTS = {400: os.path.join(ROOT, 'fonts', 'Albazi-Regular.woff2'), 700: os.path.join(ROOT, 'fonts', 'Albazi-Bold.woff2')}

# feature sets, chosen by eye (see the specimen sheets)
HERO = {'ss03': 1, 'ss06': 1, 'ss09': 1, 'ss10': 1}
HEAD = {'ss03': 1, 'ss06': 1, 'ss09': 1, 'ss12': 1}
BOOK = {'ss03': 1, 'ss09': 1, 'ss12': 1}
PLAIN = {'ss09': 1}


class RelPen(BasePen):
    """SVG path in relative commands, integer units: small and exact enough at any size."""
    def __init__(self, gs):
        super().__init__(gs); self.d = []; self.cur = (0, 0); self.start = (0, 0)
    def _r(self, p):
        x, y = round(p[0]), round(p[1]); cx, cy = self.cur; self.cur = (x, y)
        return f'{x - cx} {y - cy}'
    def _moveTo(self, p):
        x, y = round(p[0]), round(p[1]); cx, cy = self.cur
        self.d.append(f'm{x - cx} {y - cy}'); self.cur = (x, y); self.start = (x, y)
    def _lineTo(self, p): self.d.append('l' + self._r(p))
    def _qCurveToOne(self, p1, p2):
        cx, cy = self.cur; a = (round(p1[0]) - cx, round(p1[1]) - cy)
        self.d.append(f'q{a[0]} {a[1]} ' + self._r(p2))
    def _curveToOne(self, p1, p2, p3):
        cx, cy = self.cur; a = (round(p1[0]) - cx, round(p1[1]) - cy); b = (round(p2[0]) - cx, round(p2[1]) - cy)
        self.d.append(f'c{a[0]} {a[1]} {b[0]} {b[1]} ' + self._r(p3))
    def _closePath(self): self.d.append('z'); self.cur = self.start
    def path(self): return re.sub(r' -', '-', ''.join(self.d))


class Face:
    def __init__(self, path):
        tt = TTFont(path); tt.flavor = None
        import io; buf = io.BytesIO(); tt.save(buf); data = buf.getvalue()
        self.tt = TTFont(io.BytesIO(data)); self.gs = self.tt.getGlyphSet(); self.order = self.tt.getGlyphOrder()
        self.font = hb.Font(hb.Face(data)); self.upem = self.tt['head'].unitsPerEm
        cd = self.tt['GDEF'].table.GlyphClassDef; self.cls = cd.classDefs if cd else {}

    def shape(self, text, feats):
        buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
        hb.shape(self.font, buf, feats)
        out, x = [], 0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            name = self.order[info.codepoint]
            out.append((name, x + pos.x_offset, pos.y_offset, self.cls.get(name) == 3))
            x += pos.x_advance
        return out, x


def draw(face, lines, line_h, align='center', S=0.125):
    """lines: list of (glyphs, width). Returns svg markup sized in em, with marks drawn apart."""
    U = face.upem; base, marks = RelPen(face.gs), RelPen(face.gs)
    W = max(w for _, w in lines); bounds = BoundsPen(face.gs)
    for i, (glyphs, w) in enumerate(lines):
        dx = (W - w) / 2 if align == 'center' else (W - w if align == 'right' else 0)
        by = i * line_h
        for name, x, y, is_mark in glyphs:
            # font y points up, svg y points down: flip about the baseline of this line
            t = (S, 0, 0, -S, S * (dx + x), S * (by - y))
            face.gs[name].draw(TransformPen(marks if is_mark else base, t))
            face.gs[name].draw(TransformPen(bounds, t))
    x0, y0, x1, y1 = bounds.bounds or (0, 0, W * S, line_h * S)
    U = U * S; W = W * S; pad = U * 0.04
    # the box keeps the full advance width (so centring is true) and the full ink height
    x0 = min(x0, 0) - pad; x1 = max(x1, W) + pad; y0 -= pad; y1 += pad
    w, h = x1 - x0, y1 - y0
    vb = f'{round(x0)} {round(y0)} {round(w)} {round(h)}'
    em = lambda v: f'{v / U:.3f}em'
    hk = f'<path class="hk" d="{marks.path()}"/>' if marks.d else ''
    return (f'<svg class="art" xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" width="{em(w)}" height="{em(h)}" '
            f'aria-hidden="true" focusable="false"><path d="{base.path()}"/>{hk}</svg>')


def wrap(face, text, feats, max_em):
    """greedy line breaking on spaces, measured with the real shaping."""
    words, lines, cur = text.split(' '), [], ''
    for wd in words:
        trial = (cur + ' ' + wd).strip()
        if cur and face.shape(trial, feats)[1] / face.upem > max_em:
            lines.append(cur); cur = wd
        else:
            cur = trial
    if cur: lines.append(cur)
    return lines


def main(out_dir):
    faces = {w: Face(p) for w, p in FONTS.items()}
    reg, bold = faces[400], faces[700]
    data = json.loads(subprocess.run(['node', os.path.join(HERE, 'dump_meta.js')], capture_output=True, text=True, check=True).stdout)
    meta, info = data['meta'], data['info']

    # titles that two translations share are told apart by the translator's name
    count = {}
    for m in meta.values(): count[m['title_ar']] = count.get(m['title_ar'], 0) + 1

    jobs = []   # (key, text, kashida, face, feats, mode, arg)
    add = lambda *a: jobs.append(a)
    # masthead
    add('site_name', 'الرَّصائِف', 4, bold, HERO, 'line', None)
    add('mark', 'الرَّصائِف', 2, bold, HERO, 'line', None)
    add('site_subtitle', 'خِزانةُ التَّراجِم', 3, reg, HEAD, 'line', None)
    # titles of the inner pages
    for k, s in [('about', 'خَبَرُ الرَّصائِف'), ('cite', 'الاسْتِشْهادُ والعَزْو'), ('analysis', 'وُجوهُ الإحْصاء'),
                 ('lataif', 'لَطائِفُ الرَّصائِف'), ('lataif-write', 'كِتابةُ اللَّطائِف'), ('aranjiyya', 'العَرَنْجِيَّة')]:
        add('p:' + k, s, 2, bold, HERO, 'line', None)
    # shelves
    add('x_dir_ar', 'تَراجِمُ الإنجليزِ لكُتُبِ العَرَب', 2, bold, HEAD, 'line', None)
    add('x_dir_xx', 'تَراجِمُ العَرَبِ لكُتُبِ الإفْرَنْج', 2, bold, HEAD, 'line', None)
    ords = ['', 'الأولى', 'الثّانية', 'الثّالثة', 'الرّابعة', 'الخامسة', 'السّادسة', 'السّابعة', 'الثّامنة', 'التّاسعة', 'العاشرة',
            'الحادية عشرة', 'الثّانية عشرة', 'الثّالثة عشرة', 'الرّابعة عشرة']
    for c in range(1, len(ords)):
        add(f'c:{c}', f'المِئَةُ {ords[c]} للهِجْرة', 2, bold, HEAD, 'line', None)
    add('c:0', 'مَجْهول', 0, bold, HEAD, 'line', None)
    # small words on the covers and under them
    for w in ['تأليف', 'ترجمة']: add('w:' + w, w, 0, reg, PLAIN, 'line', None)
    add('w:imp', 'الرَّصائِف', 0, reg, HERO, 'line', None)
    add('x_about', 'خبرُ الكتاب', 2, reg, BOOK, 'line', None)
    add('x_read', 'اقرأ الكتاب', 2, reg, BOOK, 'line', None)
    # every book
    for src, m in meta.items():
        t = m['title_ar']; n = 1 if len(t) > 16 else 2 if len(t) > 11 else 3
        add('ct:' + src, t, n, bold, BOOK, 'cover', None)
        add('rt:' + src, t, 3, bold, HEAD, 'line', None)
        if m.get('author_ar'): add('ca:' + src, m['author_ar'], 0, reg, BOOK, 'line', None)
        i = info.get(src) or {}
        if count[t] > 1 and i.get('tr_ar'): add('ctr:' + src, 'بترجمة ' + i['tr_ar'], 0, reg, PLAIN, 'line', None)

    kashed = json.loads(subprocess.run(['node', os.path.join(HERE, 'kash_batch.js')], input=json.dumps([[j[1], j[2]] for j in jobs]),
                                       capture_output=True, text=True, check=True).stdout)
    art = {}
    for (key, _, _, face, feats, mode, _), text in zip(jobs, kashed):
        U = face.upem
        if mode == 'cover':
            # the title frame holds 88px; at 21px that is about 4.2em, smaller type for long titles
            lines = wrap(face, text, feats, 4.15)
            if len(lines) > 3: lines = wrap(face, text, feats, 5.4)
            shaped = [face.shape(l, feats) for l in lines]
            art[key] = draw(face, shaped, U * 1.42)
            art[key] = art[key].replace('class="art"', f'class="art lines-{min(len(lines), 4)}"', 1)
        else:
            art[key] = draw(face, [face.shape(text, feats)], U * 1.5, S=0.5 if key in ('site_name', 'mark', 'site_subtitle') or key.startswith('p:') else 0.125)
    os.makedirs(out_dir, exist_ok=True)
    site = {k: art.pop(k) for k in [k for k in art if k.startswith('p:')]}
    site['mark'] = art['mark']
    json.dump(site, open(os.path.join(out_dir, 'art-site.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    inline = {k: art.pop(k) for k in ('site_name', 'mark', 'site_subtitle')}
    titles = {k: art.pop(k) for k in [k for k in art if k.startswith('rt:')]}
    json.dump(titles, open(os.path.join(out_dir, 'art-titles.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    json.dump(art, open(os.path.join(out_dir, 'art.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    json.dump(inline, open(os.path.join(out_dir, 'art_inline.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    size = os.path.getsize(os.path.join(out_dir, 'art.json'))
    print(f'{len(art)} drawings, art.json {size // 1024} KB')


if __name__ == '__main__':
    main(sys.argv[1])
