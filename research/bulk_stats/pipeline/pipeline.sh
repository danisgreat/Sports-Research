#!/bin/bash
# Automated snapshot: wait for downloads -> extract -> player-by-year rebuild -> package -> checks -> tests -> notes -> commit/push.
# No LLM involved. Fails closed: any failed check stops before commit. Pushes only if the owner-approval flag file exists.
# usage: pipeline.sh ROUND [WAIT_EXCLUDE_REGEX]   e.g.  pipeline.sh round1 'fotmob|milb|euroleague|leijonat'   |   pipeline.sh round2
# Approval flag (create it to authorise the push): <scratchpad>/pipeline_run/PUSH_OK_<ROUND>
# Env: MAX_WAIT_H (default 8): proceed with what exists after this many hours of waiting.
ROUND=${1:?round name}; EXCL=${2:-NONE_NEVER_MATCHES}
S=/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad
B=$S/bulk_stats; R=/home/user/Sports-Research/research/bulk_stats; REPO=/home/user/Sports-Research
P=$B/pipeline; RUN=$S/pipeline_run; mkdir -p $RUN/logs $RUN/state
LOG=$RUN/logs/${ROUND}_$(date -u +%m%d_%H%M).log; ST=$RUN/state/$ROUND.status
BRANCH=claude/dreamy-ramanujan-t028gt; MAX_WAIT_H=${MAX_WAIT_H:-8}
[ -f "$ST" ] && grep -q "DONE" "$ST" && exit 0
[ "$ROUND" = round2 ] && ! grep -q DONE "$RUN/state/round1.status" 2>/dev/null && exit 0
exec 9>"$RUN/state/$ROUND.lock"; flock -n 9 || { echo "already running"; exit 0; }
exec >>"$LOG" 2>&1
say() { echo "$(date -u +%H:%M:%S) $*"; echo "$(date -u +%FT%TZ) $*" > "$ST"; }
fail() { say "FAILED: $*"; exit 1; }
say "start $ROUND (exclude from wait: $EXCL)"

# 1) wait for downloaders (any process whose command contains dl_<name>, except excluded names)
t0=$(date +%s)
while :; do
  run=$(pgrep -af 'dl_[a-z_0-9]*' | grep -v pgrep | grep -o 'dl_[a-z_0-9]*' | sort -u | grep -Ev "$EXCL|^dl_$|^dl_1212$|^dl_back_1212$" | tr '\n' ' ')
  [ -z "$run" ] && break
  [ $(( $(date +%s) - t0 )) -gt $(( MAX_WAIT_H * 3600 )) ] && { say "wait limit reached; proceeding with partial data; still running: $run"; break; }
  say "waiting for: $run"; sleep 300
done

# global lock: only one pipeline round may extract/package/commit at a time
exec 8>"$RUN/state/global.lock"; flock 8
mk() { [ -f "$RUN/state/$ROUND.$1" ]; }      # step marker check (resume after a container restart)
mkdone() { touch "$RUN/state/$ROUND.$1"; }
# 2) post-cutoff cleanup of Fox tables, then extractors (every folder's scripts/extract_*1212*.py and scripts/gap1212/extract_*_1212.py, plus the FotMob extractor)
if ! mk s2; then
python3 -I $P/fox_cutoff.py $B || say "warn: fox_cutoff failed"
for d in $B/*/; do
  f=$(basename $d); [ -d "$d/scripts" ] || continue; [ "$f" = pipeline ] && continue
  for x in $d/scripts/extract_*1212*.py $d/scripts/gap1212/extract_*1212*.py $( [ "$f" = soccer_r2 ] && echo $d/scripts/extract_fotmob.py ); do
    [ -f "$x" ] || continue
    case "$x" in *check*|*verify*) continue;; esac
    say "extract $f/${x#$d/}"; (cd $d && timeout 7200 python3 -I "${x#$d/}" >> "$RUN/logs/extract_$f.log" 2>&1) || say "warn: extractor failed: $x"
  done
done
python3 -I $P/fox_cutoff.py $B || true
[ -f $B/rugby_league/scripts/finish_gaps_1212.sh ] && (cd $B/rugby_league && timeout 3600 bash scripts/finish_gaps_1212.sh >> $RUN/logs/extract_rugby_league.log 2>&1)
mkdone s2; fi

# 3) player-by-year builders (manifest; each is idempotent and reads extracted tables only)
PY=$B/player_year
if ! mk s3; then
run() { say "player_year: $*"; (cd "$1" && shift && timeout 7200 "$@" >> "$RUN/logs/player_year.log" 2>&1) || say "warn: player_year step failed: $*"; }
[ -d $PY/soccer ]   && run $PY/soccer/scripts bash ./build_all.sh
[ -d $PY/basketball ] && run $PY/basketball bash scripts/run_all.sh
[ -d $PY/hockey ]   && { run $PY/hockey python3 -I scripts/build_hockey.py; run $PY/hockey python3 -I scripts/verify_hockey.py 1 2 3; }
[ -d $PY/baseball ] && { run $PY/baseball python3 -I scripts/build_baseball.py; run $PY/baseball python3 -I scripts/build_baseball_retro.py; run $PY/baseball python3 -I scripts/build_baseball_savant.py; run $PY/baseball python3 -I scripts/verify_baseball.py 1 2 3; }
[ -d $PY/american_football ] && { run $PY/american_football python3 -I scripts/build_af_player_year.py; run $PY/american_football python3 -I scripts/verify_af.py; }
[ -d $PY/afl ]      && { run $PY/afl python3 -I scripts/build_afl_player_year.py; run $PY/afl python3 -I scripts/verify_afl.py; }
[ -d $PY/rugby_league ] && { run $PY/rugby_league python3 -I scripts/build_rl_player_year.py; run $PY/rugby_league python3 -I scripts/verify_rl.py; }
[ -d $PY/tennis ]   && { run $PY/tennis python3 -I scripts/build_tennis_player_year.py; run $PY/tennis python3 -I scripts/verify_tennis.py; }
[ -d $PY/cricket ]  && { run $PY/cricket python3 -I scripts/build_player_year_cricket.py $B; run $PY/cricket python3 -I scripts/verify_player_year_cricket.py $B; }
[ -d $PY/rugby_union ] && { run $PY/rugby_union python3 -I scripts/build_player_year_rugby_union.py $B; run $PY/rugby_union python3 -I scripts/verify_player_year_rugby_union.py $B; }
# any extra builders added later: drop an executable player_year/<sport>/scripts/auto_build.sh and it runs here
for a in $PY/*/scripts/auto_build.sh; do [ -x "$a" ] && run $(dirname $a) bash ./auto_build.sh; done
find $PY -name '_intermediate' -prune -exec rm -rf {} + ; find $PY -name '__pycache__' -prune -exec rm -rf {} +
mkdone s3; fi

# 4) package + sync into the repo
if ! mk s4; then
STG=$S/pkg/stage_$ROUND; rm -rf "${STG:?}"
F="$(cd $R && ls -d */ | tr -d '/' | tr '\n' ' ') pipeline player_year"
python3 -I $S/pkg/package.py $B "$STG" $(echo $F | tr ' ' '\n' | sort -u | tr '\n' ' ') >> "$LOG" 2>&1 || fail "package"
cd "$STG" || fail "stage missing"
for f in */; do f=${f%/}; rm -rf "${R:?}/${f:?}"; cp -a "$f" "$R/$f"; done
cd $R && find . \( -name 'data_backup_*' -o -name 'data_prev_*' \) -prune -exec rm -rf {} + ; find . -name '*.bak_12*' -delete
rm -rf "${STG:?}"
mkdone s4; fi
cd $REPO || fail "repo"
N=$(git status --porcelain -uall research/bulk_stats | wc -l); say "changed files: $N"
[ "$N" -gt 0 ] || { say "nothing to push"; exit 0; }

# 5) checks (fail closed)
python3 $P/precheck.py > "$RUN/logs/precheck_$ROUND.txt" 2>&1; tail -4 "$RUN/logs/precheck_$ROUND.txt" | sed 's/^/  /'
grep -q '^BIG \[\]' "$RUN/logs/precheck_$ROUND.txt" && grep -q '^PRICE-HEADERS 0' "$RUN/logs/precheck_$ROUND.txt" && grep -q '^SECRETS \[\]' "$RUN/logs/precheck_$ROUND.txt" || fail "precheck (size/price/secrets)"
python3 -I $P/header_scan.py $REPO || fail "header scan (suspect column names; see log)"
say "pytest"; (cd $REPO && timeout 1500 python3 -m pytest -q 2>&1 | tail -3) | tee -a "$LOG" | grep -q ' passed' || fail "pytest"
grep -q 'failed' <(cd $REPO && tail -1 "$LOG") && fail "pytest reported failures"

# 6) notes, commit, push (only with the owner's approval flag)
if [ ! -f "$RUN/PUSH_OK_$ROUND" ]; then say "READY_NOT_PUSHED: checks passed; create $RUN/PUSH_OK_$ROUND and rerun to push"; exit 0; fi
python3 -I $P/notes.py $REPO $ROUND $N || fail "notes"
python3 -I $P/chunk_push.py $REPO $BRANCH "Bulk statistics: automated snapshot ($ROUND)" 350 || fail "commit/push"
say "DONE $ROUND: pushed $(git -C $REPO rev-parse --short HEAD)"
