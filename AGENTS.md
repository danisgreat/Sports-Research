# Working here without waiting

For coding agents. These rules cover speed only; [CONTRIBUTING.md](CONTRIBUTING.md) and [CORE.md](CORE.md) decide what may change. The figures come from an audit of 33,024 tool calls made between June 2026 and 1 January 2027.

## Long jobs

- Start anything that may take over a minute as a background job, then do other work. You are told when it finishes.
- Never wait with a fixed `sleep`. Half of the fixed sleeps whose job finished partway ran on for 49 seconds or more.
- If nothing else can be done, wait once, for a marker the job writes on success **and** on failure, checking every 2 seconds. Do not poll in a chain: 415 chains used 1,307 calls where 415 would have done.

  ```bash
  (python fit.py > fit.log 2>&1; echo "exit $?" > fit.done) &
  until [ -f fit.done ]; do sleep 2; done; cat fit.done; tail -5 fit.log
  ```

- Delete an old marker before starting the job again.

## Tests

- While editing, run only the test files that cover the change.
- Before publishing, run all of `ml/tests` once, in the background. Use the command in [ml/README.md](ml/README.md).

## Searching

- Search tracked files with `git grep -n "text" -- ml research`. It was 4 to 5 times faster than `grep -r` here.
- `git grep` skips untracked data. For data folders, name the exact folder; never search from the home or repository root.

## Git

- Keep the working clone outside Google Drive and OneDrive. Syncing `.git` adds `desktop.ini` files that Git reads as broken branches, and fetches can then fail.
- A light clone leaves out 830 MB of NBA archives that no code reads, and downloads old file versions only when needed:

  ```bash
  git clone --filter=blob:none --no-checkout https://github.com/danisgreat/Sports-Research.git
  cd Sports-Research
  git config core.longpaths true
  git sparse-checkout set --no-cone '/*' '!research/verified_history/2026-10-17-nba/' '!research/verified_history/2026-10-17-nba-gap-fill/'
  git checkout main
  ```

## Web pages

- Send independent searches and page reads together in one message.
- Do not request a page again after a 403 or 404. Of 32 repeats after a failure, 25 failed again. Take the next route in [SOURCES.md](SOURCES.md).
- Keep the pauses and `robots.txt` checks in the fetchers. They are deliberate.
