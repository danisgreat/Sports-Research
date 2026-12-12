# Liiga (Finland) results, 2021-22 to 5 December 2026

Your cards have included Liiga games ("Finland SM Liiga"), but the learning store held one Liiga game, so those cards had
no data pack. This folder turns the Liiga download in [research/bulk_stats/ice_hockey](../../bulk_stats/ice_hockey/README.md)
(liiga.fi's public API, which the access check allows for every reader, scripts included; 5,678 requests, all HTTP 200)
into a LEARN-v1 export: `build_export.py <download folder>`.

- Regular season and playoffs only (play-out and promotion qualifiers left out). 2,812 games: 2,165 decided in
  regulation, 410 in overtime, 237 by shootout. The one game already in the store (LIIGA:2701384) is left out.
- Score check: a regulation game's three regulation periods sum to the final; an overtime or shootout game is level after
  regulation and the final differs by one (the shootout winner's goal counted, as in the NHL rows).
- IDs: 2026-27 games keep liiga.fi's seven-digit ID (`LIIGA:<id>`, as the store already had); earlier seasons number
  games from 1 each season, so they carry the season (`LIIGA:<season>:<id>`).
- Team names are liiga.fi's (HPK, Ilves, Kärpät, …), as the store already had them.
- Ingested as LEARN-v1 sequence 22, 0 quarantined. A pack for a Liiga game on 6 December now reads CURRENT, with season,
  last-10 and rest-day facts and a frozen reference.

Each extract line names its raw API body's SHA-256 (receipts in the bulk_stats folder). Captured after the games: for
history and studies, not known-at forecasts. Liiga's terms of use could not be read (the page is a script shell).
