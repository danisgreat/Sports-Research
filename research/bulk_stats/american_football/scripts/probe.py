import sys
sys.path.insert(0, sys.argv[1] + "/scripts")
from fetchlib import Fetcher
F = Fetcher(sys.argv[1])
for u in sys.argv[2:]:
    name = "probe/" + u.split("://")[1].replace("/", "__")
    try:
        st, body = F.get(u, name)
        print(st, len(body or b""), u)
    except Exception as e:
        print("ERR", e, u)
