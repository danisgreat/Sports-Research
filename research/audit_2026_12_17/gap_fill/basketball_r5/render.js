// Headless render (unmodified Playwright Chromium identity) of eurobasket-family games-schedule pages.
// Usage: NODE_PATH=/opt/node22/lib/node_modules node render.js <out.json> <url> [<url>...]
// Writes, per URL, the rendered text of each game row (date, teams, result, box-score link) as JSON.
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const out = process.argv[2]; const urls = process.argv.slice(3);
  const res = fs.existsSync(out) ? JSON.parse(fs.readFileSync(out)) : {};
  const browser = await chromium.launch();
  for (const url of urls) {
    if (res[url]) continue;
    const ctx = await browser.newContext(); const page = await ctx.newPage();
    try {
      await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
      await page.waitForTimeout(4000);
      const rows = await page.$$eval('.FullGamesDetails', ds => ds.map(d => {
        const rnd = (d.querySelector('.FullGamesRound') || {}).innerText || '';
        return Array.from(d.querySelectorAll('.FullGamesContent')).map(c => ({
          round: rnd,
          date: (c.querySelector('.FullGamesDate') || {}).innerText || '',
          teams: (c.querySelector('.FullGamesTeam') || {}).innerText || '',
          result: (c.querySelector('.FullGamesResult') || {}).innerText || '',
          href: ((c.querySelector('.FullGamesResult a') || {}).href) || ''
        }));
      }).flat());
      const seasons = await page.$$eval('select option', os => os.map(o => o.value + '|' + o.innerText));
      res[url] = { status: 'OK', rows, seasons, fetched: new Date().toISOString() };
    } catch (e) { res[url] = { status: 'ERR ' + e.message }; }
    await ctx.close();
    fs.writeFileSync(out, JSON.stringify(res, null, 1));
    await new Promise(r => setTimeout(r, 1500));
  }
  await browser.close();
})();
