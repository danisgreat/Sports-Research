import sys; sys.path.insert(0,'/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2/scripts')
from off_lib import *
urls = [("https://www.premierleague.com/en/matches","official/pl_matches_page.html"),
        ("https://www.uefa.com/uefachampionsleague/fixtures-results/","official/uefa_ucl_fixtures.html"),
        ("https://www.ligue1.com/","official/ligue1_home.html"),
        ("https://www.ligaportugal.pt/","official/ligaportugal_home.html"),
        ("https://eredivisie.nl/","official/eredivisie_home.html"),
        ("https://www.mlssoccer.com/schedule/scores","official/mls_scores.html"),
        ]
for u,n in urls:
    try:
        st,b = get(u,n)
        print(st, len(b or b''), u)
    except Exception as e:
        print("ERR", type(e).__name__, e, u)
