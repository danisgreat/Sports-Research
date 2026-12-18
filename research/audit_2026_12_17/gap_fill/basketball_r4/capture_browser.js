// Headless Chromium loader for Flashscore season results pages.
// Usage: node capture_browser.js <jobs.tsv> <raw_dir>
//   jobs.tsv lines: <key>\t<url>
// For each job: loads the page (default headless UA, no spoofing), saves the main HTML to <raw_dir>/<key>.html,
// clicks "Show more matches" until it is gone, and saves the body of every same-site feed response the PAGE ITSELF
// makes to <raw_dir>/<key>.feedN.txt. This script never builds a feed request or header of its own.
// Requests to hosts other than flashscore.com / flashscore.ninja, and images/fonts/media, are not sent.
const fs = require('fs'), path = require('path');
const { chromium } = require('/opt/node22/lib/node_modules/playwright');
const [jobsFile, rawDir] = process.argv.slice(2);
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const jobs = fs.readFileSync(jobsFile, 'utf8').split('\n').filter(Boolean).map(l => l.split('\t'));
  const proxy = process.env.HTTPS_PROXY || process.env.https_proxy;
  const browser = await chromium.launch({ headless: true, proxy: proxy ? { server: proxy } : undefined });
  for (const [key, url] of jobs) {
    const done = path.join(rawDir, key + '.done.json');
    if (fs.existsSync(done)) continue;
    // fresh context per season page: no state is carried from one page to the next
    const ctx = await browser.newContext({ locale: 'en-US', timezoneId: 'UTC' });
    await ctx.route('**/*', route => {
      const req = route.request(); const h = new URL(req.url()).hostname;
      const ok = /(^|\.)flashscore\.(com|ninja)$/.test(h);
      if (!ok || ['image', 'font', 'media'].includes(req.resourceType())) return route.abort();
      return route.continue();
    });
    if (ctx.routeWebSocket) await ctx.routeWebSocket(/.*/, ws => ws.close()); // live-push sockets are not needed
    const page = await ctx.newPage(); let n = 0; const feeds = []; let status = null;
    page.on('response', async resp => {
      const u = resp.url();
      if (/\/x\/feed\/t[a-z]*_/.test(u) || /\/x\/feed\/tr_/.test(u)) {
        try { const b = await resp.text(); n++; const f = `${key}.feed${n}.txt`;
          fs.writeFileSync(path.join(rawDir, f), b); feeds.push({ f, url: u, status: resp.status(), bytes: b.length }); } catch (e) {}
      }
    });
    let clicks = 0, err = '';
    try {
      const r = await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 }); status = r.status();
      fs.writeFileSync(path.join(rawDir, key + '.html'), await r.text());
      if (status === 200) {
        await sleep(2500);
        for (;;) {
          const more = page.locator('a.event__more, [data-testid="wcl-buttonLink"]:has-text("Show more matches"), a:has-text("Show more matches")').first();
          if (!(await more.count()) || !(await more.isVisible().catch(() => false))) break;
          await more.click({ timeout: 10000 }); clicks++; await sleep(2500);
          if (clicks > 60) break;
        }
      }
    } catch (e) { err = String(e).slice(0, 2000); }
    const rows = await page.locator('[id^="g_3_"]').count().catch(() => -1);
    fs.writeFileSync(done, JSON.stringify({ key, url, status, clicks, feeds, dom_rows: rows, err, final_url: page.url(), at: new Date().toISOString() }));
    console.log(key, status, 'clicks', clicks, 'feeds', n, 'dom_rows', rows, err.replace(/\s+/g, ' ').slice(0, 900));
    await ctx.close(); await sleep(2000);
    if (status === 403 || status === 429) { console.log('STOP: block status'); break; }
  }
  await browser.close();
})();
