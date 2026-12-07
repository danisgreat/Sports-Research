import sys,datetime
R='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/reports_r2/raw/'
# stdin lines: gid|outlet|headline|url|flag(optional)   ; gid|NONE for not found ; nsearch recorded as arg
n=0
with open(R+'hockey_rows.psv','a') as f:
    for l in sys.stdin:
        l=l.rstrip('\n')
        if l.strip(): f.write(l+'\n'); n+=1
print(n,'lines added')
