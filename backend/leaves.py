"""Rasaif — splits every book into leaves for the reader: runs of consecutive pairs whose text together comes to
about two A4 pages (an Arabic page and its English facing page). The reader shows one leaf at a time and never
holds the whole book; this file only lists where each leaf begins."""
import json, sqlite3, sys
DB, OUT = sys.argv[1], sys.argv[2]
BUDGET, MAXPAIRS = 4500, 40          # characters of Arabic and English together; pairs per leaf at most
c = sqlite3.connect(DB)
leaves = {}
for (src,) in c.execute('select source from books'):
    starts, size, count = [], 0, 0
    for seq, ln in c.execute('select seq, length(coalesce(ar,"")) + length(coalesce(en,"")) from pairs where source=? order by seq', (src,)):
        if not starts or (size + ln > BUDGET and count) or count >= MAXPAIRS:
            starts.append(seq); size = count = 0
        size += ln; count += 1
    # store as differences, to keep the file small
    leaves[src] = [starts[0]] + [b - a for a, b in zip(starts, starts[1:])]
json.dump(leaves, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(leaves), 'books', sum(len(v) for v in leaves.values()), 'leaves')
