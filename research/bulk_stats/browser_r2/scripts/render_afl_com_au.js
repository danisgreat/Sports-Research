// Renders ALLOWED www.afl.com.au pages in headless Chromium; requests to any other host (RULES_UNKNOWN API hosts) are aborted.
const { chromium } = require('playwright');
const fs = require('fs'), zlib = require('zlib'), path = require('path');
const out = process.argv[2];
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ userAgent: 'Mozilla/5.0 (research data download)' });
  const aborted = new Set();
  await ctx.route('**/*', r => { const h = new URL(r.request().url()).hostname; if (h === 'www.afl.com.au') r.continue(); else { aborted.add(h); r.abort(); } });
  for (const [name, url] of [['aflw_matches', 'https://www.afl.com.au/aflw/matches'], ['draft_order', 'https://www.afl.com.au/draft']]) {
    const p = await ctx.newPage();
    try { await p.goto(url, { waitUntil: 'load', timeout: 45000 }); await p.waitForTimeout(6000);
      const html = await p.content(); fs.writeFileSync(path.join(out, name + '.rendered.html.gz'), zlib.gzipSync(html));
      const txt = await p.evaluate(() => document.body.innerText); console.log(name, html.length, 'chars html;', txt.length, 'chars text'); console.log(txt.replace(/\s+/g,' ').slice(0, 300));
    } catch (e) { console.log(name, 'ERR', String(e).slice(0, 120)); }
    await p.close();
  }
  console.log('aborted hosts:', [...aborted].join(', '));
  await b.close();
})();
