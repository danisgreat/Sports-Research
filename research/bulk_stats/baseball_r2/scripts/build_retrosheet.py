"""Raw Retrosheet files (via Chadwick Bureau mirror) -> data/retrosheet_*.csv . Offline; run after dl_github.py."""
import csv, gzip, io, os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, fetch
R = "https://raw.githubusercontent.com/chadwickbureau/retrosheet/master/seasons/"
OUT = os.path.join(common.ROOT, "data")
def w(name, header):
    f = open(os.path.join(OUT, name) + ".tmp", "w", newline="", encoding="utf-8"); c = csv.writer(f); c.writerow(header); return f, c
GL_COLS = ["date", "game_number", "day_of_week", "visitor", "visitor_league", "visitor_game_no", "home", "home_league", "home_game_no",
           "visitor_score", "home_score", "outs_played", "day_night", "completion_info", "forfeit_info", "protest_info", "park_id", "attendance", "duration_min",
           "visitor_line_score", "home_line_score"]
TEAM_STAT = ["ab", "h", "2b", "3b", "hr", "rbi", "sh", "sf", "hbp", "bb", "ibb", "so", "sb", "cs", "gidp", "ci", "lob", "pitchers_used", "ind_er", "team_er", "wp", "balks", "po", "a", "e", "pb", "dp", "tp"]
def main():
    os.makedirs(OUT, exist_ok=True)
    f1, g = w("retrosheet_gamelog.csv", ["competition", "season", "source_url"] + GL_COLS + ["v_" + s for s in TEAM_STAT] + ["h_" + s for s in TEAM_STAT] +
        ["ump_hp_id", "ump_hp", "ump_1b_id", "ump_1b", "ump_2b_id", "ump_2b", "ump_3b_id", "ump_3b", "ump_lf_id", "ump_lf", "ump_rf_id", "ump_rf",
         "v_manager_id", "v_manager", "h_manager_id", "h_manager", "win_pitcher_id", "win_pitcher", "lose_pitcher_id", "lose_pitcher", "save_pitcher_id", "save_pitcher",
         "gwrbi_id", "gwrbi", "v_start_pitcher_id", "v_start_pitcher", "h_start_pitcher_id", "h_start_pitcher"] +
        [f"{s}_lineup_{i}_{k}" for s in "vh" for i in range(1, 10) for k in ("id", "name", "pos")] + ["additional_info", "acquisition_info"])
    f2, ginfo = w("retrosheet_game_info.csv", ["season", "game_id", "source_url", "key", "value"])
    f3, lu = w("retrosheet_lineups.csv", ["season", "game_id", "source_url", "event", "player_id", "player_name", "home_flag", "batting_order", "field_position"])
    f4, pl = w("retrosheet_plays.csv", ["season", "game_id", "source_url", "seq", "inning", "home_flag", "player_id", "count", "pitches", "play"])
    f5, er = w("retrosheet_earned_runs.csv", ["season", "game_id", "source_url", "pitcher_id", "earned_runs"])
    f6, ros = w("retrosheet_rosters.csv", ["season", "team", "source_url", "player_id", "last", "first", "bats", "throws", "team_code", "position"])
    f7, tm = w("retrosheet_teams.csv", ["season", "team", "league", "city", "name", "source_url"])
    for y in range(2021, 2027):
        u = f"{R}{y}/TEAM{y}"
        if not common.have(u): continue
        teams = [l.split(",") for l in common.read_raw(u).decode("latin1").splitlines() if l.strip()]
        for t in teams: tm.writerow([y, *t[:4], u])
        gu = f"{R}{y}/GL{y}.TXT" if common.have(f"{R}{y}/GL{y}.TXT") else f"{R}{y}/gl{y}.txt"
        if common.have(gu):
            for r in csv.reader(io.StringIO(common.read_raw(gu).decode("latin1"))):
                cols = r[:21] + r[21:49] + r[49:77] + r[77:89] + r[89:93] + r[93:99] + r[99:101] + r[101:105] + r[105:159] + r[159:161]
                g.writerow(["MLB", y, gu] + cols)
        files = []
        for t in teams:
            if t[0] == "ALS": continue
            files.append(f"{R}{y}/{y}{t[0]}.{'EVA' if t[1] == 'A' else 'EVN'}")
            ru = f"{R}{y}/{t[0]}{y}.ROS"
            if common.have(ru):
                for r in csv.reader(io.StringIO(common.read_raw(ru).decode("latin1"))): ros.writerow([y, t[0], ru, *r[:7]])
        for p in ["ALWC", "NLWC", "ALD1", "ALD2", "NLD1", "NLD2", "ALDS", "NLDS", "ALCS", "NLCS", "WS", "ASG", "ALS", "NLS", "ALL"]: files.append(f"{R}{y}/{y}{p}.EVE")
        for eu in files:
            if not common.have(eu): continue
            gid = None; seq = 0
            for line in common.read_raw(eu).decode("latin1").splitlines():
                p = next(csv.reader([line])) if '"' in line else line.split(",")
                k = p[0]
                if k == "id": gid = p[1]; seq = 0
                elif k == "info": ginfo.writerow([y, gid, eu, p[1], ",".join(p[2:])])
                elif k in ("start", "sub"): lu.writerow([y, gid, eu, k, p[1], p[2], p[3], p[4], p[5]])
                elif k == "play": seq += 1; pl.writerow([y, gid, eu, seq, p[1], p[2], p[3], p[4], p[5], ",".join(p[6:])])
                elif k == "data" and p[1] == "er": er.writerow([y, gid, eu, p[2], p[3]])
    for f in (f1, f2, f3, f4, f5, f6, f7):
        f.close(); tmp = f.name; fin = tmp[:-4]
        if os.path.getsize(tmp) > 3_000_000:
            common.gz_commit(tmp, fin + ".gz")
            if os.path.exists(fin): os.remove(fin)
        else:
            os.replace(tmp, fin)
            if os.path.exists(fin + ".gz"): os.remove(fin + ".gz")
if __name__ == "__main__": main()
