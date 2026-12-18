const { chromium } = require('/opt/node-tools/node_modules/playwright');
(async () => {
  const ids = process.argv.slice(3); const out = process.argv[2];
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ timezoneId: 'Asia/Phnom_Penh' });
  const page = await ctx.newPage(); const res = [];
  for (const id of ids) {
    await page.goto(`https://www.flashscore.com/match/football/${id}/#/match-summary`, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(5000);
    const t = await page.innerText('body');
    res.push('#### ' + id + '\n' + t.slice(0, 2500));
    await page.waitForTimeout(2000);
  }
  require('fs').writeFileSync(out, res.join('\n'));
  await browser.close();
})();
