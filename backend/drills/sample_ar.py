import json,random,sys
pool=json.load(open('drills/pool_ar.json'))
start,n,seed=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3])
TOP=['asabiyya','hilm','muruwwa','adab','futuwwa','haya','najda','hazm','ajz','himma','anafa','kays','safah','jah','tarf','hasab','ird','dhimam','jiwar','ghayra','karam','khuluq','ra_y','tadbir','hila','siyasa','umran','surur','ghamm','tarab','uns','samar','majlis','hasad','zuhd','wara','lahw','hanin','lam_yazal','kada','innama','ma_illa','layta','labudd','rubba','qalla_ma','hayhat','idha_fujaa','lamma','mulk','dawla']
R=random.Random(seed)
for i in range(start,start+n):
    keys=[TOP[i%len(TOP)]]
    while len(keys)<3:
        k=R.choice(TOP)
        if k not in keys: keys.append(k)
    books=set();print(f'#{i}')
    for k in keys:
        c=[p for p in pool[k] if p[1] not in books]
        c=c[R.randrange(min(len(c),40)):][:2]
        books.add(c[0][1])
        for p in c: print(f' {k}|{p[0]}|{p[1][:20]}|{p[4]}\n      {p[3]}')
