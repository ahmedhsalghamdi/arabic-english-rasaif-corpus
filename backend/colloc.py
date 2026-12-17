import re, sqlite3, json
DB = '.wrangler/state/v3/d1/miniflare-D1DatabaseObject/0c21a280f8948177574d558e3463b0c7de8f190e274a19310e880b2dc64134e1.sqlite'
c = sqlite3.connect(DB)
dirs = {s: d for s, d in c.execute('select source, dir from books')}
C = ['competent idea','human society','serious thought','former conviction','are active','inevitable result','chain of mountains',
 'public opinion','civil war','play(?:s|ed)? (?:a|an|the) (?:\\w+ )?(?:part|role)','took place','take place','make (?:a|the) decision','great importance',
 'point of view','in the light of','turning point','golden age','public interest','draw(?:s|n)? (?:the )?attention','pa(?:y|id) attention',
 'take(?:n)? into (?:account|consideration)','natural resources','in the first place','at the same time','give (?:an?|some) idea','vicious circle',
 'make progress','made progress','the masses','foreign polic','great extent','to a (?:great|large) extent','on the other hand','in other words','as a matter of fact',
 'the first time','strong desire','deep impression','great effort','every effort','spare no','heavy loss','bitter','burning question','the reason (?:for|why)',
 'it is (?:clear|evident|obvious) that','plays? an important','important role','in spite of','as well as','moral','political','social','economic',
 'national','struggle for','sense of','spirit of','public life','private life','daily life','way of life','state of affairs','line of','under the influence',
 'mother tongue','historical background','modest','in (?:a|its|the) (?:\\w+ )?context','open mind','vital','progress','civilization','humanity']
rows = [r for r in c.execute('select source, seq, ar, en from pairs') if dirs.get(r[0]) != 'ar']
res = {}
for p in C:
    rx = re.compile(r'\b' + p, re.I); hits = [(s, q, a, e) for s, q, a, e in rows if rx.search(e or '')]
    res[p] = hits
    print(f'{len(hits):4}  {p}')
json.dump({k: [list(h) for h in v] for k, v in res.items()}, open('colloc_hits.json', 'w'), ensure_ascii=False)
