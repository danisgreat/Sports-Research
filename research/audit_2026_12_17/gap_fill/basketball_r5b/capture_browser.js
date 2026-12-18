// Headless Chromium loader for JS-only results pages (tulospalvelu.basket.fi).
// Usage: node capture_browser.js <jobs.tsv> <raw_dir>   (jobs lines: <key>\t<url>)
// Loads each page with Playwright's default headless identity (no spoofing), waits for it to settle, saves the
// rendered DOM text to <key>.txt and the body of every JSON response the PAGE ITSELF requested to <key>.respN.json
// (with the request URL, any api_key parameter redacted). This script never builds a request of its own.
const fs = require('fs'), path = require('path');
const { chromium } = require('/opt/node22/lib/node_modules/playwright');
const [jobsFile, rawDir] = process.argv.slice(2);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const redact = u => u.replace(/(api_key|apikey|key|token)=[^&]*/gi, '$1=REDACTED');
(async () => {
  const jobs = fs.readFileSync(jobsFile, 'utf8').split('\n').filter(Boolean).map(l => l.split('\t'));
  const proxy = process.env.HTTPS_PROXY || process.env.https_proxy;
  const browser = await chromium.launch({ headless: true, proxy: proxy ? { server: proxy } : undefined });
  for (const [key, url] of jobs) {
    const done = path.join(rawDir, key + '.done.json');
    if (fs.existsSync(done)) continue;
    const ctx = await browser.newContext({ locale: 'fi-FI', timezoneId: 'Europe/Helsinki' });
    await ctx.route('**/*', route => {
      const req = route.request();
      if (['image', 'font', 'media'].includes(req.resourceType())) return route.abort();
      const h = new URL(req.url()).hostname;
      if (/googletagmanager|google-analytics|plausible|doubleclick|adservice/.test(h)) return route.abort();
      return route.continue();
    });
    const page = await ctx.newPage(); let n = 0; const resps = [];
    page.on('response', async resp => {
      const ct = (resp.headers()['content-type'] || '');
      if (!/json/.test(ct)) return;
      try { const b = await resp.text(); n++; const f = `${key}.resp${n}.json`;
        fs.writeFileSync(path.join(rawDir, f), b); resps.push({ f, url: redact(resp.url()), status: resp.status(), bytes: b.length }); } catch (e) {}
    });
    let status = null, err = '';
    try {
      const r = await page.goto(url, { waitUntil: 'networkidle', timeout: 90000 }); status = r ? r.status() : null;
      await sleep(2500);
      fs.writeFileSync(path.join(rawDir, key + '.txt'), await page.evaluate(() => document.body.innerText));
    } catch (e) { err = String(e).slice(0, 300); }
    fs.writeFileSync(done, JSON.stringify({ key, url, status, err, resps, retrieved_utc: new Date().toISOString() }, null, 1));
    console.log(key, status, err, resps.length);
    await ctx.close(); await sleep(1500);
  }
  await browser.close();
})();
