import json
s=open('/home/claude/src/repo/js/i18n.js').read(); a=s.index('const UI = {'); b=s.index('\n};',a)+3
meta=open('/home/claude/meta.js').read().rstrip(); meta=meta[:-2].rstrip()+',\n'+open('/home/claude/corpus/meta_new.js').read()+'};\n'
meta+='Object.assign(BOOK_META, '+json.dumps(json.load(open('/home/claude/corpus/meta_xx.json')),ensure_ascii=False)+');\n'
t=open('/home/claude/template2.html').read().replace('/*__UI__*/',s[a:b]).replace('/*__META__*/',meta).replace('/*__GENRES__*/',open('/home/claude/genres.js').read()).replace('/*__META_XX__*/', open('/home/claude/book_info.js').read())
t=t.replace('<link rel="preconnect" href="https://fonts.googleapis.com">','<meta name="claude:search" content="Search page of a corpus of translations between Arabic and European languages: a library of bound covers on shelves, search with phrase, required, excluded and grouped words, results narrowed by book and century, night reading, and a reader for each book.">\n<link rel="preconnect" href="https://fonts.googleapis.com">',1)
open('/home/claude/out2/index.html','w').write(t)
