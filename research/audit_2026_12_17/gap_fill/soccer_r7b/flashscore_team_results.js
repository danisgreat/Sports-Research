const { chromium } = require('/opt/node-tools/node_modules/playwright');
(async () => {
  const [url, out, maxClicks] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForTimeout(4000);
  try { await page.click('#onetrust-reject-all-handler', { timeout: 3000 }); } catch (e) {}
  for (let i = 0; i < parseInt(maxClicks); i++) {
    const link = page.locator(':text("Show more matches"):visible');
    if (await link.count() === 0) break;
    await link.first().click();
    await page.waitForTimeout(3500);
  }
  const n = await page.locator('[class*="event__match"]').count();
  for (let i = 0; i < n; i += 5) { await page.locator('[class*="event__match"]').nth(i).scrollIntoViewIfNeeded(); await page.waitForTimeout(250); }
  await page.waitForTimeout(1500);
  const rows = await page.evaluate(() => {
    const res = []; let hdr = '';
    document.querySelectorAll('.event__header, .headerLeague, [class*="event__match"], [class*="wclLeagueHeader"]').forEach(el => {
      const c = el.className || '';
      if (/header|Header/.test(c) && !/event__match/.test(c)) { hdr = el.textContent.replace(/\s+/g, ' ').trim(); return; }
      if (/event__match/.test(c)) {
        const q = (sel) => { const x = el.querySelector(sel); return x ? x.textContent.replace(/\s+/g, ' ').trim() : ''; };
        res.push([hdr, el.id, q('.event__time'), q('[class*="event__homeParticipant"]'), q('[class*="event__awayParticipant"]'),
                  q('[class*="event__score--home"]'), q('[class*="event__score--away"]'), q('[class*="event__part--home"]'), q('[class*="event__part--away"]'),
                  el.textContent.replace(/\s+/g, ' ').trim()].join(' || '));
      }
    });
    return res;
  });
  require('fs').writeFileSync(out, rows.join('\n') + '\n');
  await browser.close();
})();
