"""Rebuilds words.json (form -> [lex, root]) from analysed pairs.jsonl files, so it never depends on one long run."""
import json, sys
from collections import Counter, defaultdict
fc = defaultdict(Counter)
for path in sys.argv[2:]:
    for line in open(path, encoding='utf-8'):
        r = json.loads(line)
        for n, l, t in zip(r['ar_norm'].split(' '), r['ar_lex'].split(' '), r['ar_root'].split(' ')):
            if n != '_': fc[n][(l, t)] += 1
words = {f: list(c.most_common(1)[0][0]) for f, c in fc.items()}
for f, (l, t) in list(words.items()): words.setdefault(l, [l, t])
json.dump(words, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False)
print('forms', len(words))
