import json,random,sys
pool=json.load(open('drills/pool.json'))
start,n,seed=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3])
TOP=['plan','idea','thereis','can','when','only','through','according','regarding','consequently','despite','information','inorderto','eachother','sametime','called','fail','against','towards','seem','source','support','leader','others','person','largenum','tookplace','suffer','takecare','factthat','level','actually','usedto','early','practice','study','enjoy','feelings','wellknown','personal','control','adopt','conviction','humble','efforts','impression','activity','indicate','main','late','finish','additional','simply','lesson','reflect','challenge','criticism','healthy']
used=set(json.load(open('drills/used.json'))) if len(sys.argv)>4 else set()
R=random.Random(seed);out=[]
for i in range(start,start+n):
    keys=[TOP[i%len(TOP)]]
    while len(keys)<3:
        k=R.choice(TOP[:40]);
        if k not in keys: keys.append(k)
    books=set();pick=[]
    for k in keys:
        c=[p for p in pool[k] if p[1] not in books and p[0] not in used]
        c=c[R.randrange(min(len(c),60)):][:2]
        for p in c: pick.append((k,p))
        books.add(c[0][1])
    print(f'#{i}')
    for k,p in pick: print(f' {k}|{p[0]}|{p[1][:22]}|{p[3]}\n      {p[4]}')
