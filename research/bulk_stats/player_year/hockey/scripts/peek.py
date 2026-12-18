import sys,gzip,csv
csv.field_size_limit(10**9)
for p in sys.argv[1:]:
    op = gzip.open if p.endswith('.gz') else open
    with op(p,'rt',encoding='utf-8',newline='') as f:
        r=csv.reader(f); h=next(r); rows=[next(r,None) for _ in range(2)]
    print('=====',p); print(h)
    for x in rows: print(x)
