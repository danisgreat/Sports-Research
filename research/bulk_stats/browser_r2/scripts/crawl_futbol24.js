// Polite resumable crawler for www.futbol24.com through headless Chromium (Playwright). Raw rendered HTML only.
// robots.txt (read via the browser 2026-12-09) disallows /api/, /stats/, /match/details, /breadcrumb/, /dev-settings: never requested.
// ml.source_audit.audit() = ALLOWED for /national/.., /international/.., /team/.., /match/.. paths.
// All hosts other than www.futbol24.com are aborted in the browser (ads, analytics, assets host which the proxy refuses anyway).
// Resume: re-run the same command; URLs already in RECEIPTS.csv are skipped.  Stop on 403/429/challenge: STOPPED_HOSTS.txt.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), zlib = require('zlib'), crypto = require('crypto');
const ROOT = path.resolve(__dirname, '..');
const RAW = path.join(ROOT, 'raw', 'futbol24');
const RECEIPTS = path.join(ROOT, 'RECEIPTS.csv');
const STOP = path.join(ROOT, 'STOPPED_HOSTS.txt');
const DELAY_MS = 4000;
const HOST = 'www.futbol24.com';
const TODAY = '2026-12-09';

const COMPS = [ // [label, comp path, [seasons newest first]]
  ['Ligue 1', 'national/France/Ligue-1', ['2026-2027', '2025-2026', '2024-2025', '2023-2024', '2022-2023', '2021-2022']],
  ['Eredivisie', 'national/Netherlands/Eredivisie', ['2026-2027', '2025-2026', '2024-2025', '2023-2024', '2022-2023', '2021-2022']],
  ['Primeira Liga', 'national/Portugal/Primeira-Liga', ['2026-2027', '2025-2026', '2024-2025', '2023-2024', '2022-2023', '2021-2022']],
  ['EFL Championship', 'national/England/Championship', ['2026-2027', '2025-2026', '2024-2025', '2023-2024', '2022-2023', '2021-2022']],
  ['MLS', 'national/United-States/MLS', ['2026', '2025', '2024', '2023', '2022', '2021']],
  ['MLS Cup Playoffs', 'national/United-States/MLS-Cup-Playoffs', ['2026', '2025', '2024', '2023', '2022', '2021']],
  ['Copa Libertadores', 'international/CONMEBOL/Copa-Libertadores', ['2026', '2025', '2024', '2023', '2022', '2021']],
];
const SUBS = ['', '/results', '/fixtures', '/table', '/statistics'];

const sleep = ms => new Promise(r => setTimeout(r, ms));
function done() {
  const s = new Set();
  if (fs.existsSync(RECEIPTS)) for (const l of fs.readFileSync(RECEIPTS, 'utf8').split('\n').slice(1)) { const c = l.split(','); if (c[0]) s.add(c[0]); }
  return s;
}
if (!fs.existsSync(RECEIPTS)) fs.writeFileSync(RECEIPTS, 'url,host,http,bytes_gz,sha256_gz,raw_path,kind,fetched_at,note\n');
const seen = done();
let browser, page, lastReq = 0, n = 0;
const MAXN = +(process.env.MAXN || 1e9);

function rawPath(u) { return path.join(RAW, new URL(u).pathname.replace(/^\/+|\/+$/g, '').replace(/[^A-Za-z0-9._\-\/]/g, '_') + '.html.gz'); }
function receipt(u, http, buf, rp, kind, note) {
  const sha = buf ? crypto.createHash('sha256').update(buf).digest('hex') : '';
  fs.appendFileSync(RECEIPTS, [u, HOST, http, buf ? buf.length : 0, sha, rp ? path.relative(ROOT, rp) : '', kind, new Date().toISOString(), note || ''].join(',') + '\n');
}
async function get(u, kind) { // returns html string or null; honours stop rules
  if (n >= MAXN) { console.log('MAXN reached'); process.exit(0); }
  const rp = rawPath(u);
  if (seen.has(u)) return fs.existsSync(rp) ? zlib.gunzipSync(fs.readFileSync(rp)).toString('utf8') : null;
  const wait = lastReq + DELAY_MS - Date.now(); if (wait > 0) await sleep(wait);
  lastReq = Date.now(); n++;
  let resp;
  try { resp = await page.goto(u, { timeout: 45000, waitUntil: 'domcontentloaded' }); await sleep(1200); }
  catch (e) { receipt(u, 'ERR', null, null, kind, String(e.message).split('\n')[0].slice(0, 80)); seen.add(u); console.log('ERR', u); return null; }
  const st = resp.status();
  if (st === 403 || st === 429 || st === 503) {
    fs.appendFileSync(STOP, `${HOST} browser_r2 HTTP ${st} at ${u} on ${new Date().toISOString()}; host stopped, no retry, no bypass\n`);
    receipt(u, st, null, null, kind, 'STOPPED'); console.log('STOP', st, u); await browser.close(); process.exit(3);
  }
  const html = await page.content();
  if (/Just a moment|cf-challenge|Attention Required|captcha/i.test(html.slice(0, 20000))) {
    fs.appendFileSync(STOP, `${HOST} browser_r2 challenge page at ${u} on ${new Date().toISOString()}; host stopped, no retry, no bypass\n`);
    receipt(u, st, null, null, kind, 'CHALLENGE'); console.log('CHALLENGE', u); await browser.close(); process.exit(3);
  }
  seen.add(u);
  if (st !== 200) { receipt(u, st, null, null, kind, 'not saved'); console.log(st, u); return null; }
  const gz = zlib.gzipSync(Buffer.from(html, 'utf8'));
  fs.mkdirSync(path.dirname(rp), { recursive: true }); fs.writeFileSync(rp, gz);
  receipt(u, st, gz, rp, kind, '');
  console.log(st, kind, u, gz.length);
  return html;
}
const matchLinks = h => [...new Set([...h.matchAll(/href="(\/match\/[^"#?]*)"/g)].map(m => m[1]))];
const teamLinks = h => [...new Set([...h.matchAll(/href="(\/team\/[^"\/#?]+\/[^"\/#?]+)"/g)].map(m => m[1]))];

(async () => {
  browser = await chromium.launch({ args: ['--no-sandbox'] });
  const ctx = await browser.newContext();
  page = await ctx.newPage();
  await page.route('**/*', r => { const h = new URL(r.request().url()).host; (h === HOST) ? r.continue() : r.abort(); });
  const wanted = new Map(); // match url -> true, keyed by comp-season prefix priority
  const matchesByPrefix = {};
  const targets = []; // [label, compPath, season]
  const maxSeasons = 6;
  for (let i = 0; i < maxSeasons; i++) for (const [lab, cp, ss] of COMPS) if (ss[i]) targets.push([lab, cp, ss[i]]);
  const teamsDone = new Set();
  for (const [lab, cp, season] of targets) {
    const base = `https://${HOST}/${cp}/${season}`;
    const collected = [];
    let tablePage = null;
    for (const s of SUBS) {
      const h = await get(base + s, 'league' + (s || '_main').replace('/', '_'));
      if (h && s === '/table') tablePage = h;
      if (h) collected.push(...matchLinks(h));
    }
    // team results pages (last 50 matches per team, so only useful for the two newest seasons of each competition)
    if (tablePage && (season === '2026-2027' || season === '2026' || season === '2025-2026' || season === '2025')) {
      for (const t of teamLinks(tablePage)) {
        const tu = `https://${HOST}${t}/results`;
        if (teamsDone.has(tu)) continue; teamsDone.add(tu);
        const h = await get(tu, 'team_results');
        if (h) collected.push(...matchLinks(h));
      }
    }
    const pre = `/${cp}/${season}`;
    const mine = [...new Set(collected)].filter(m => m.includes(pre + '/') ).filter(m => { const d = m.slice(7, 17).replace(/\//g, '-'); return d <= TODAY; });
    console.log(`MATCHES ${lab} ${season}: ${mine.length}`);
    for (const m of mine) await get(`https://${HOST}${m}`, 'match');
  }
  console.log('ALL DONE');
  await browser.close();
})().catch(e => { console.error('FATAL', e); process.exit(1); });
