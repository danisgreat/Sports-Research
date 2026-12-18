import subprocess,re,gzip,csv,os,sys
out=subprocess.run(['git','status','--porcelain','-uall','research/bulk_stats'],capture_output=True,text=True).stdout.splitlines()
files=[l[3:] for l in out if not l.startswith(' D') and not l.startswith('D ')]
print('changed/new files',len(files))
price=re.compile(r'(odds|price|spread|moneyline|ticket|fantasy|salary|bookmak|over_under)',re.I)
sec=re.compile(r'(AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY|api[_-]?key\s*[=:]\s*[\'"]?[A-Za-z0-9]{20,})',re.I)
big=[];ph=[];sh=[]
for f in files:
    if not os.path.isfile(f): continue
    sz=os.path.getsize(f)
    if sz>95*2**20: big.append(f)
    if not re.search(r'\.(csv|tsv|csv\.gz|tsv\.gz|txt|md|json|py|sh)$',f): continue
    try:
        op=gzip.open if f.endswith('.gz') else open
        with op(f,'rt',errors='replace') as fh:
            head=fh.readline()
            if f.endswith(('.csv','.csv.gz','.tsv','.tsv.gz')) and price.search(head): ph.append((f,head[:150]))
            if sz<20*2**20:
                txt=head+fh.read()
                if sec.search(txt): sh.append(f)
    except Exception as e: pass
print('BIG',big);print('PRICE-HEADERS',len(ph)); [print(' ',p) for p in ph[:15]]
print('SECRETS',sh[:10])
