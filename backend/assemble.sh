#!/bin/bash
# merges the three analysis outputs and builds SQL + the page
set -e
C=/home/claude/corpus; M=$C/merged; rm -rf $M; mkdir -p $M
cat $C/out/pairs.jsonl $C/out_waf/pairs.jsonl $C/out_dh/pairs.jsonl $C/out_new/pairs.jsonl $C/out_xx/pairs.jsonl > $M/pairs.jsonl
python3 -I /home/claude/build/words_from_pairs.py $M/words.json $M/pairs.jsonl
python3 -I - <<'PY'
import json
C='/home/claude/corpus'
json.dump(json.load(open(f'{C}/csv_xx/books.json')),open(f'{C}/merged/books.json','w'),ensure_ascii=False)
PY
rm -rf $C/sql && cd /home/claude/build && node build_sql.mjs $M $C/sql
cd /home/claude && python3 -I - <<'PY'
import json
s=open('src/repo/js/i18n.js').read(); a=s.index('const UI = {'); b=s.index('\n};',a)+3
meta=open('meta.js').read().rstrip()
assert meta.endswith('};')
meta=meta[:-2].rstrip()+',\n'+open('corpus/meta_new.js').read()+'};\n'
xx=json.load(open('corpus/meta_xx.json'))
meta+='Object.assign(BOOK_META, '+json.dumps(xx,ensure_ascii=False)+');\n'
t=open('template2.html').read().replace('/*__UI__*/',s[a:b]).replace('/*__META__*/',meta).replace('/*__GENRES__*/',open('genres.js').read()).replace('/*__META_XX__*/','')
t=t.replace('<link rel="preconnect" href="https://fonts.googleapis.com">','<meta name="claude:search" content="Search page of a corpus of translations between Arabic and European languages: choose the translation direction, expand a shelf of books grouped by Hijri century, see an info card on hover, read any book pair by pair, and search with Arabic and the other language side by side.">\n<link rel="preconnect" href="https://fonts.googleapis.com">',1)
open('out2/index.html','w').write(t)
PY
du -sh $C/sql; ls $C/sql | wc -l
