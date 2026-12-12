// Polite resumable crawler for www.nationalleague.ch (Swiss National League, ice hockey) through headless Chromium (Playwright).
// robots.txt (read via the browser 2026-12-09) states the site renders from /api and explicitly Allows /api/content, /api/games, /api/teams,
// /api/player, /api/videocenter for crawlers (Disallow: /api otherwise).  ml.source_audit = ALLOWED for /api/games, /api/teams, /api/player, /game/.
// Per season: GET /api/games?season=<Y>&lang=de-CH (list of games), then for every finished non-exhibition game the page /game/<id>, whose own
// XHR /api/games/<id> is captured.  Other hosts (firebase, tag manager, video SDK) are aborted.  4 s between page loads. Stop on 403/429/challenge.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), zlib = require('zlib'), crypto = require('crypto');
const ROOT = path.resolve(__dirname, '..', '..');
const RECEIPTS = path.join(ROOT, 'RECEIPTS_nl_gap1212.csv'), STOP = path.join(ROOT, 'STOPPED_HOSTS.txt');
const HOST = 'www.nationalleague.ch', DELAY_MS = 4000;
const SEASONS = ['2025', '2026', '2027'];  // 2021: list saved, game pages answer 'Seite nicht gefunden' (no per-game data for 2020-21)
const MAXN = +(process.env.MAXN || 1e9);
const sleep = ms => new Promise(r => setTimeout(r, ms));
if (!fs.existsSync(RECEIPTS)) fs.writeFileSync(RECEIPTS, 'url,host,http,bytes_gz,sha256_gz,raw_path,kind,fetched_at,note\n');
const seen = new Set(fs.readFileSync(RECEIPTS, 'utf8').split('\n').slice(1).map(l => l.split(',')[0]).filter(Boolean));
let browser, page, lastReq = 0, n = 0, caught = [];
const rawFor = (u, ext) => path.join(ROOT, 'raw', 'nl_gap1212', new URL(u).pathname.replace(/^\/+|\/+$/g, '').replace(/[^A-Za-z0-9._\-\/]/g, '_') + ext);
function receipt(u, http, gz, rp, kind, note) {
  fs.appendFileSync(RECEIPTS, [u, HOST, http, gz ? gz.length : 0, gz ? crypto.createHash('sha256').update(gz).digest('hex') : '', rp ? path.relative(ROOT, rp) : '', kind, new Date().toISOString(), (note || '').replace(/,/g, ';')].join(',') + '\n');
}
function stop(why, u, st) { fs.appendFileSync(STOP, `${HOST} ice_hockey_r2 ${why} at ${u} on ${new Date().toISOString()}; host stopped, no retry, no bypass\n`); receipt(u, st, null, null, 'STOPPED', why); console.log('STOP', why, u); }
function writeGz(rp, buf) { const gz = zlib.gzipSync(buf); fs.mkdirSync(path.dirname(rp), { recursive: true }); fs.writeFileSync(rp, gz); return gz; }
async function pace() { const w = lastReq + DELAY_MS - Date.now(); if (w > 0) await sleep(w); lastReq = Date.now(); n++; if (n > MAXN) { console.log('MAXN reached'); await browser.close(); process.exit(0); } }
async function guard(st, u) { if ([403, 429, 503].includes(st)) { stop('HTTP ' + st, u, st); await browser.close(); process.exit(3); } }
(async () => {
  browser = await chromium.launch({ args: ['--no-sandbox'] });
  page = await (await browser.newContext()).newPage();
  await page.route('**/*', rt => { new URL(rt.request().url()).host === HOST ? rt.continue() : rt.abort(); });
  page.on('response', async r => { try { if (/\/api\/games\/\d+/.test(r.url()) && r.status() === 200) caught.push({ u: r.url(), body: await r.text() }); } catch (e) { } });
  for (const S of SEASONS) {
    const lu = `https://${HOST}/api/games?season=${S}&lang=de-CH`;
    let list;
    const lp = rawFor(`https://${HOST}/api/games_season_${S}`, '.json.gz');
    if (seen.has(lu) && fs.existsSync(lp)) list = JSON.parse(zlib.gunzipSync(fs.readFileSync(lp)).toString());
    else {
      await pace(); caught = [];
      const r = await page.goto(lu, { timeout: 45000 }); await guard(r.status(), lu);
      const body = await r.text(); try { list = JSON.parse(body); } catch (e) { receipt(lu, r.status(), null, null, 'games_list', 'not JSON'); seen.add(lu); continue; }
      const gz = writeGz(lp, Buffer.from(body)); receipt(lu, r.status(), gz, lp, 'games_list', `season ${S}: ${list.length} games`); seen.add(lu);
      console.log('LIST', S, list.length);
    }
    const HELD = '/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/browser_r2/raw/nl/api/games/';
    const todo = list.filter(g => g.status === 'finished' && !g.isExhibition && g.date.slice(0,10) <= '2026-12-09' && !fs.existsSync(HELD + g.gameId + '.json.gz')).sort((a, b) => a.date < b.date ? 1 : -1);
    console.log('GAMES', S, todo.length);
    for (const g of todo) {
      const gu = `https://${HOST}/game/${g.gameId}`;
      if (seen.has(gu)) continue;
      await pace(); caught = [];
      let r;
      try { r = await page.goto(gu, { timeout: 60000, waitUntil: 'networkidle' }); await sleep(1200); } catch (e) { receipt(gu, 'ERR', null, null, 'game_page', String(e.message).split('\n')[0].slice(0, 80)); seen.add(gu); console.log('ERR', gu); continue; }
      await guard(r.status(), gu);
      const html = await page.content();
      if (/Just a moment|cf-challenge-running|captcha-container/i.test(html.slice(0, 30000))) { stop('challenge page', gu, r.status()); await browser.close(); process.exit(3); }
      const hp = rawFor(gu, '.html.gz'); const hgz = writeGz(hp, Buffer.from(html)); receipt(gu, r.status(), hgz, hp, 'game_page', (await page.title()).slice(0, 80)); seen.add(gu);
      const c = caught.find(x => x.u.includes('/api/games/' + g.gameId));
      if (c) { const jp = rawFor(`https://${HOST}/api/games/${g.gameId}`, '.json.gz'); const jgz = writeGz(jp, Buffer.from(c.body)); receipt(c.u, 200, jgz, jp, 'game_api_json', ''); }
      console.log(200, g.date.slice(0, 10), g.gameId, c ? 'json' : 'NO-JSON');
    }
  }
  console.log('ALL DONE'); await browser.close();
})().catch(e => { console.error('FATAL', e); process.exit(1); });
