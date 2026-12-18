// Polite resumable crawler for theahl.com (AHL official site) through headless Chromium (Playwright).
// theahl.com robots.txt: only "Disallow: /wp-admin/"; ml.source_audit = ALLOWED for /stats/... paths. The site renders its stats pages with its own
// Angular app, which loads the HockeyTech "statview" views and JSONP feeds from lscluster.hockeytech.com (robots 404 -> NO_RULES_FILE, audit allows).
// The browser only executes the site's own page; this script never reads, stores or reuses the page's client key (URLs are redacted before they are logged
// or written to RECEIPTS). All other hosts (ads, analytics, assets.leaguestat.com, firebase, social) are aborted in the browser.
// Pages: month schedule pages (/stats/schedule/-1/<season>/<month>) then one /stats/game-center/<id> per FINAL game.
// Stop rules: HTTP 403/429/503 or a challenge page ends the host for good (exit 3, STOPPED_HOSTS.txt). 4 s between page loads.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), zlib = require('zlib'), crypto = require('crypto');
const ROOT = path.resolve(__dirname, '..');
const RECEIPTS = path.join(ROOT, 'RECEIPTS.csv'), STOP = path.join(ROOT, 'STOPPED_HOSTS.txt');
const HOST = 'theahl.com', ALLOW = new Set(['theahl.com', 'lscluster.hockeytech.com', 'ajax.googleapis.com']);
const DELAY_MS = 4000;
// season ids (verified by title): RS = 94-4k, playoffs = 92-4k.  [id, label, months, expected title fragment]
const SEASONS = [
  [94, '2026-27 RS', [10, 11, 12], 'Regular Season'],
  [92, '2026 Calder Cup Playoffs', [4, 5, 6], 'Playoffs'],
  [90, '2025-26 RS', [10, 11, 12, 1, 2, 3, 4], 'Regular Season'],
  [88, '2025 Calder Cup Playoffs', [4, 5, 6], 'Playoffs'],
  [86, '2024-25 RS', [10, 11, 12, 1, 2, 3, 4], 'Regular Season'],
  [84, '2024 Calder Cup Playoffs', [4, 5, 6], 'Playoffs'],
  [82, '2023-24 RS', [10, 11, 12, 1, 2, 3, 4], 'Regular Season'],
  [80, '2023 Calder Cup Playoffs', [4, 5, 6], 'Playoffs'],
  [78, '2022-23 RS', [10, 11, 12, 1, 2, 3, 4], 'Regular Season'],
  [76, '2022 Calder Cup Playoffs', [4, 5, 6], 'Playoffs'],
  [74, '2021-22 RS', [10, 11, 12, 1, 2, 3, 4], 'Regular Season'],
  [72, '2021 Calder Cup Playoffs', [4, 5, 6], 'Playoffs'],
];
const MAXN = +(process.env.MAXN || 1e9);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const redact = u => u.replace(/([?&](?:key|token|apikey|api_key)=)[^&]*/gi, '$1REDACTED');
if (!fs.existsSync(RECEIPTS)) fs.writeFileSync(RECEIPTS, 'url,host,http,bytes_gz,sha256_gz,raw_path,kind,fetched_at,note\n');
const seen = new Set(fs.readFileSync(RECEIPTS, 'utf8').split('\n').slice(1).map(l => l.split(',')[0]).filter(Boolean));
let browser, page, lastReq = 0, n = 0, jsonBuf = [];
function receipt(u, http, gz, rp, kind, note) {
  fs.appendFileSync(RECEIPTS, [redact(u), HOST, http, gz ? gz.length : 0, gz ? crypto.createHash('sha256').update(gz).digest('hex') : '', rp ? path.relative(ROOT, rp) : '', kind, new Date().toISOString(), (note || '').replace(/,/g, ';')].join(',') + '\n');
}
const rawFor = (u, ext) => path.join(ROOT, 'raw', 'ahl', new URL(u).pathname.replace(/^\/+|\/+$/g, '').replace(/[^A-Za-z0-9._\-\/]/g, '_') + ext);
function stop(why, u, st) {
  fs.appendFileSync(STOP, `${HOST} browser_r2 ${why} at ${u} on ${new Date().toISOString()}; host stopped, no retry, no bypass\n`);
  receipt(u, st, null, null, 'STOPPED', why); console.log('STOP', why, u);
}
// returns {html, title} or null
async function load(u, kind, wait) {
  if (n >= MAXN) { console.log('MAXN reached'); await browser.close(); process.exit(0); }
  const w = lastReq + DELAY_MS - Date.now(); if (w > 0) await sleep(w);
  lastReq = Date.now(); n++; jsonBuf = [];
  let resp;
  try { resp = await page.goto(u, { timeout: 60000, waitUntil: 'networkidle' }); await sleep(wait || 1500); }
  catch (e) { receipt(u, 'ERR', null, null, kind, String(e.message).split('\n')[0].slice(0, 80)); seen.add(u); console.log('ERR', u); return null; }
  const st = resp.status();
  if ([403, 429, 503].includes(st)) { stop('HTTP ' + st, u, st); await browser.close(); process.exit(3); }
  const html = await page.content();
  if (/Just a moment|cf-challenge-running|Attention Required|captcha-container/i.test(html.slice(0, 30000)) && !/hockeytech|statview/i.test(html.slice(0, 60000))) { stop('challenge page', u, st); await browser.close(); process.exit(3); }
  return { html, st, title: await page.title() };
}
function save(u, kind, r) {
  const rp = rawFor(u, '.html.gz'); const gz = zlib.gzipSync(Buffer.from(r.html, 'utf8'));
  fs.mkdirSync(path.dirname(rp), { recursive: true }); fs.writeFileSync(rp, gz); receipt(u, r.st, gz, rp, kind, r.title.slice(0, 80)); seen.add(u);
  return rp;
}
(async () => {
  browser = await chromium.launch({ args: ['--no-sandbox'] });
  page = await (await browser.newContext()).newPage();
  await page.route('**/*', rt => { const h = new URL(rt.request().url()).host; ALLOW.has(h) ? rt.continue() : rt.abort(); });
  page.on('response', async r => { // keep the JSONP/JSON bodies of the stats feeds the page itself loaded
    try { const u = r.url(); if (/lscluster\.hockeytech\.com\/feed\//.test(u) && r.status() === 200) jsonBuf.push({ u, body: await r.text() }); } catch (e) { }
  });
  for (const [sid, label, months, frag] of SEASONS) {
    let ok = null;
    for (const m of months) {
      const mu = `https://${HOST}/stats/schedule/-1/${sid}/${m}`;
      let games = [];
      if (seen.has(mu)) { const gj = rawFor(mu, '.games.json'); if (!fs.existsSync(gj)) continue; games = JSON.parse(fs.readFileSync(gj, 'utf8')); }
      else {
        const r = await load(mu, 'schedule_month', 2500); if (!r) continue;
        if (!r.title.includes(frag) || r.title.includes('undefined')) { receipt(mu, r.st, null, null, 'schedule_month', 'SKIPPED title mismatch: ' + r.title.slice(0, 60)); seen.add(mu); console.log('SKIP', label, m, r.title); continue; }
        // game ids of rows that say Final (row = nearest ancestor with short text), page's own links only
        games = await page.evaluate(() => { const out = new Set(); document.querySelectorAll('tr a[href*="game-center/"]').forEach(a => { const tr = a.closest('tr'); if (tr && /Final/.test(tr.innerText)) out.add(a.href.split('game-center/')[1]); }); return [...out]; });
        const rp = save(mu, 'schedule_month', r); fs.writeFileSync(rawFor(mu, '.games.json'), JSON.stringify(games));
        console.log(`MONTH ${label} m=${m}: ${games.length} final games`);
      }
      for (const g of games) {
        const gu = `https://${HOST}/stats/game-center/${g}`;
        if (seen.has(gu)) continue;
        const r = await load(gu, 'game_center', 2500); if (!r) continue;
        const rp = save(gu, 'game_center', r);
        // feed bodies (key redacted in the recorded URL; bodies are data only)
        const bundle = jsonBuf.filter(j => /view=(gameSummary|gameCenterPlayByPlay|gameCenterPreview|getGameSettings)/.test(j.u)).map(j => ({ view: (j.u.match(/view=(\w+)/) || [])[1], body: j.body }));
        if (bundle.length) { const jp = rawFor(gu, '.feeds.json.gz'); const jgz = zlib.gzipSync(Buffer.from(JSON.stringify(bundle))); fs.writeFileSync(jp, jgz); receipt(gu + '#feeds', 200, jgz, jp, 'game_feeds', bundle.map(b => b.view).join('+')); }
        console.log(200, 'game_center', g, r.title.slice(0, 60));
      }
    }
  }
  console.log('ALL DONE'); await browser.close();
})().catch(e => { console.error('FATAL', e); process.exit(1); });
