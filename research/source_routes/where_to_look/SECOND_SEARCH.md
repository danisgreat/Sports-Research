# Second search, 23 December 2026: sites that let Claude open one page

87 more sites were tried with the Claude page reader and 13 worked. Read this after the guide for your sport. Scripts must not read these sites.

## English club sites: what works (tested 23 December 2026)

30 sites checked with Claude's page reader: 3 accepted (6 rows), 27 rejected. Each accepted site covers that club's own games only. Note facts only, never text.

| Competition | Line-ups | Team news | Time and venue | Results | Referee |
|---|---|---|---|---|---|
| EFL League Two | Shrewsbury Town match page, both teams (read after the game; the hour it fills in was not seen) | Shrewsbury Town news, usually the day before, but the tested interview named nobody out | Shrewsbury Town home page | Shrewsbury Town match page, with corners and cards | **None** |
| National League | **None** | Barrow news: postponements, transfers, previews; no injuries seen | Barrow news items; its fixtures page is empty | Barrow match reports are headlined in the news list | **None** |
| Premier League | Aston Villa match centre: empty three days before, not tested on match day | Aston Villa "Team news for ..." article, seen three days before the game | Aston Villa match centre | Not listed as a source | **None** |

### Order for a League Two game this week
1. The club's own row if it is Shrewsbury Town (home to Swindon Town, 26 December, 3pm), Newport County or Exeter City (see SOCCER.md).
2. The other team's row, if it is one of those three.
3. Otherwise no permitted source was found. Write the fact as unknown; do not read silence as "nobody is out".

### Gaps
- No permitted page for referees, and none for the whole league (line-ups, injuries, results or table).
- 24 sites (16 in the League Two list, 8 in the Premier League and Championship list) came back empty, so neither their terms nor their facts could be read. Home page and terms page were tried for each, and a news or fixtures page for Walsall, Crewe and Notts County. They did not refuse us. The owner can open them in a normal browser.
- Colchester United is readable but its terms ban automated tools. Football League World bans automated retrieval. The Independent's rules file answered 402. The last two were not opened.

## Soccer, second round: 26 more sites (tested 23 December 2026)

Five sites accepted (six rows), 21 rejected. This adds to SOCCER.md; the proof is in the evidence files. All pages were read one at a time with Claude's page reader. Do not send a script to any of them. Most addresses are one tested example: find the newest page of the same kind and note facts only.

### What is new

| Competition | Fact | First | Second | When it is there |
|---|---|---|---|---|
| Turkey Super Lig | Injuries, players one booking from a ban | **Fanatik** match page | **CNN Türk** local preview, then ajansspor.com | CNN Türk: seen the day before. Fanatik: read after the game |
| Turkey Super Lig | Line-ups | tff.org (official) | **Fanatik** match page | Fanatik goes from probable to confirmed at the same address |
| Turkey Super Lig | Referee | tff.org | **Fanatik**, **CNN Türk** | CNN Türk: seen the day before |
| Turkish Cup | Probable line-ups, venue, referee | **Fanatik** match page | None tested | Seen about seven hours before the start |
| Turkish Cup | Day's games and times | **CNN Türk** matches of the day | tff.org | Morning of the game |
| Israel State Cup | Injuries, bans, time, venue | **ONE** club article | sport5.co.il for dates and times only | Seen two days before the game |
| Primeira Liga | Injuries | abola.pt | **Benfica** coach's preview, Benfica games only | Day before |
| Copa del Rey | Round-of-16 ties (5 to 7 January 2027) | **Vozpópuli** draw article | None tested | After the draw, 18 December |

### Cautions
- **Fanatik:** check whether the eleven is probable (*muhtemel*) or confirmed. Its menu links to betting tips; skip it. The page gave two different week numbers for one game.
- **CNN Türk:** the preview covered the home side only. It was tested for Gaziantep, so other clubs may have none.
- **ONE:** no terms of use could be found, so the owner may want to decide on it. The article covers one side and has no date in its text. Its team pages are empty for this reader. Its rules close the betting section (`/cat/winner`).
- **Benfica:** only absences raised at the press conference, never a full list. Its rules file is readable now and names no AI reader.

### Still missing
- **Primeira Liga:** league table, full injury and ban lists. Benfica's table page shows an error. FPF, Maisfutebol and O Jogo answered 403; Record's terms bar collecting.
- **La Liga, Serie A, Coupe de France:** no independent second source for team news or line-ups. The Spanish papers could not be opened or had no team news; ANSA, Calciomercato and ici.fr have terms that bar it.
- **UEFA competitions, Women's Champions League included:** nothing. UEFA's terms bar robots, systematic collecting and AI use.
- **NWSL:** an official availability report exists at nwslsoccer.com/availability-report, but the terms bar automated access. It was not opened; the owner can read it by hand.
- **Israel State Cup:** line-ups and referees.
- **Brazil, Poland, Austria:** nothing gained.

### Existing rows to withdraw
- **uefa.com**, in `PREGAME_SOURCES.csv` and `COMPETITION_ROUTES.csv`: terms 6.2 bar it. Any other route that reads UEFA's own data should be checked against the same terms.

## Second pass: cricket, ice hockey, college and Korean basketball, Top 14, general news

Read on 23 December 2026, 10:12 to 10:28 UTC, with Claude's page reader only. Of 31 sites, 5 are accepted (9 rows) and 26 rejected. Facts seen are in the evidence files; reasons are in PREGAME_SOURCE_REJECTIONS.csv. Scripts must not read these sites.

### Where to look

| Competition | Fact | First | Then | When |
|---|---|---|---|---|
| Big Bash League | Elevens, toss | Sky Sports scorecard, from the scores page | CricketNmore (first pass) | After the toss; minute not measured |
| Big Bash League | Umpires, match referee | Sky Sports scorecard | None | Seen during play; earlier posting not proven |
| Big Bash League | Fixtures, grounds | CricketTimes series page | CricketNmore | Any time. Its clock fits UTC+10 for every ground: confirm the start |
| Men's Tests | Injuries, squads | Dawn sport (New Zealand in Australia tested) | Sky Sports (England), CricketTimes | Day before |
| World Juniors | Czech line-ups, team news, fixtures | Czech federation front page | Czech Television | Reports follow each game; no time zone shown |
| ICE Hockey League | Coach changes, previews | League news page | Austrian federation game centre | Day before |
| Alps Hockey League | Postponements | Alps items on the ICE news page | Austrian federation game centre | Undated items: confirm the round |

### Still missing

- **Ice hockey:** no injury list for the ICE, Alps, Czech or Slovak leagues, and no officials before a game. No Canadian squad for the World Juniors.
- **Cricket:** nothing for WBBL, Sheffield Shield, Super Smash or SA20. No permitted pitch note for any game.
- **Basketball:** no SEC or NCAA report. No new Korean source.
- **Top 14:** no new source. Use the league match sheet and Ultimate Rugby from the first pass.

### Check next

- 24 December, 07:30 to 08:15 UTC: when do the elevens and umpires appear on Sky's page for Renegades v Hurricanes?
- 26 December: does the Czech federation post the line-up before Czechia v Norway?
