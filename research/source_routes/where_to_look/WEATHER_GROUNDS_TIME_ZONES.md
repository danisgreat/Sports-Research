# Shared pregame sources: weather, grounds, time zones, officials, news, travel

Checked 23 December 2026, 08:54 to 09:37 UTC. Addresses and tests are in `PREGAME_SOURCES.csv` and the evidence files; refused sites are in `PREGAME_SOURCE_REJECTIONS.csv`.

## Where to look

| Fact | First | Second | Third | When |
|---|---|---|---|---|
| Hourly weather, any country | MET Norway (venue coordinates) | Aviation Weather Center TAF for gusts and thunder (nearest airport) | DWD MOSMIX (nearest station) | Day before, 3 h before, at the start. TAF covers only 24 to 30 h |
| United States | National Weather Service hourly table | MET Norway | TAF | 7 days ahead |
| Canada, UK, Ireland, Sweden, Germany | National row (Canada: next 24 h only) | MET Norway | TAF | Day before and game day |
| Japan, Singapore and others | MET Norway | TAF | JMA or WMO page (area or daily only) | Day before |
| Rain now | US radar picture | METAR from the nearest airport | none | Last 2 hours |
| Warnings | National page (US, Canada); MeteoAlarm (Europe) | WMO daily forecast | none | Day before and game day |
| Air quality, smoke | AirNow (US only) | none | none | Game day |
| Ground position, capacity | Wikidata item file | club or stadium site | none | Once a season |
| Altitude | Open Topo Data | none | none | Once a season |
| NFL roof, surface, neutral ground | nflverse file (ignore its betting columns) | club site | none | Decision is due 90 min before kickoff |
| Referees | Turkish federation; PRO (MLS, NWSL) | none | none | Türkiye: at least a day before. PRO: match week |
| Injury and team news pointers | The club's or league's own page (sport files) | Bluesky account of the club or league | Kagi News, then the agent's own web search | Evening before and game day |

**Weather check.** Boxing Day Test, MCG, 26 December, 11:00 local: MET Norway 19.5 °C, 6.6 m/s; MOSMIX 18.2 °C, 8.2 m/s. Two models often differ this much; put both on the card when the gap is larger. Convert knots with 0.514 and mph with 0.447.

**Heat.** The ATP rule is listed (30.1 and 32.2 °C WBGT). Forecasts do not give WBGT, so never state that a limit will be reached; give temperature and humidity.

**Bing News should go.** Its feed notice allows only a personal feed reader. Kagi News replaces it as a pointer: free, no key, CC BY-NC, one edition a day at about 10:00 UTC, so up to a day old. It cannot search for a team: open the sport's file and look for the team name. It is machine-written, so check every item at the outlet it names.

**Bluesky accounts tested.** Address: `https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed?actor=NAME&limit=15&filter=posts_no_replies`
- Named an absence or roster move this week: `nuggets.bsky.social`, `echl.bsky.social`.
- Active this week, but no absence seen: `nba.com`, `wnba.com`, `sixersnba.bsky.social`, `theahl.com`, `texasstars.bsky.social`, `mkeadmirals.bsky.social`, `thepwhl.com`, `nwslsoccer.com`, `liiga.fi`, `mancity.com`, `senators.bsky.social`.
- Idle for months, do not use: `sabres.com`, `winnipegjets.com`, `seattlekraken.com`, `capitals.bsky.social`, `evertonfc.com`, `tottenhamhotspur.com`.
- No official account found for the NFL, NBL, AFL, NRL, Premier League, La Liga or Serie A. Many fan accounts look official.

## Time zones

Use Python `zoneinfo` with the ground's IANA zone, and take the offset for the game's own date. Source: IANA release notes, `https://data.iana.org/time-zones/tzdb/NEWS`.

**Fault found: this computer has release 2026c; 2026f is current.** It puts Winnipeg one hour out: Manitoba stayed on UTC-5 from 31 October 2026. The NHL feed agrees (San Jose at Winnipeg, 28 December, offset -05:00). Winnipeg Jets and Manitoba Moose home games are affected, and north-west Ontario. Cuba also stays on UTC-4 until November 2027. The owner should update the `tzdata` package.

Traps, already right in the installed release unless marked:
- Southern summer time now: Sydney, Melbourne, Hobart +11; Adelaide +10:30; New Zealand +13; Chile -3. None in Queensland (+10), Northern Territory (+9:30) or Western Australia (+8).
- Lord Howe moves by 30 minutes (+11 and +10:30).
- No clock change: Arizona -7, Saskatchewan -6, most of Mexico -6 (Tijuana follows the US), Iran +3:30, Türkiye +3, Paraguay -3, Kazakhstan +5.
- New in 2026: British Columbia stays on -7, Alberta and Northwest Territories on -6, Morocco on 0. Manitoba on -5 (**wrong here**).
- Greenland: Nuuk -2, summer -1.

## Rest and travel: one worked example

San Francisco 49ers at Kansas City Chiefs, Sunday 27 December 2026, 16:25 US Eastern (15:25 local).
1. **Last game** (nflverse file): 49ers 17 December at the Chargers; Chiefs 21 December at home.
2. **Rest** = game date minus last game date, both in local dates: 49ers 10 days, Chiefs 6. For daily sports use hours between starts in UTC.
3. **Distance** by the great-circle formula from Wikidata coordinates: Levi's Stadium 37.4034, -121.97 to Arrowhead 39.0489, -94.4839 = 2,399 km. Chiefs 0 km. This assumes the 49ers went home in between.
4. **Clock change** on the game date: -8 to -6 = 2 hours east.

Confirm the ground every time: nine 2026 NFL games were at neutral grounds.

## Gaps: nothing permitted found

- Rain radar outside the United States. The Australian Bureau of Meteorology refused us; its anonymous file server was not opened (owner's decision).
- New Zealand's own forecast; air quality in Australia; a lightning map.
- Heat rules for the Australian Open, WTA, Cricket Australia, NRL and AFLW. Football Australia's page opens but its terms allow personal browser reading only.
- A source that announces roof decisions for tennis, AFL, cricket or baseball.
- One referee site for many sports. Spain's page is current but the names are in pictures.
- A free news search by team. GDELT answered 429 today; its licence is open, so test it again.
