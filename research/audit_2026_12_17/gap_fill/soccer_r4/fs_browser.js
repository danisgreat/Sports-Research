// Loads Flashscore season results pages in the pre-installed headless Chromium (its own, unmodified identity),
// clicks "Show more matches" until the season is complete and saves ONLY the responses the page itself receives:
// the page HTML and the same-site results feed blocks. No request is built or signed by this script.
// usage: node fs_browser.js <raw_dir> <slug>=<url> ...
const { chromium } = require('/opt/node22/lib/node_modules/playwright');
const fs = require('fs'), path = require('path'), crypto = require('crypto');
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const rawDir = process.argv[2];
  const jobs = process.argv.slice(3).map(a => { const i = a.indexOf('='); return [a.slice(0, i), a.slice(i + 1)]; });
  const b = await chromium.launch({ headless: true, proxy: { server: process.env.HTTPS_PROXY } });
  for (const [slug, url] of jobs) {
    const dir = path.join(rawDir, slug);
    if (fs.existsSync(path.join(dir, 'meta.json'))) { console.log('cached', slug); continue; }
    fs.mkdirSync(dir, { recursive: true });
    // fresh browser context per page: after a few page views in one context the site opens a
    // "switch language version?" dialog that covers the button (an ordinary UI prompt, not a block)
    const ctx = await b.newContext();
    // do not even ask for third-party ad/analytics hosts (the session proxy refuses them anyway)
    await ctx.route(u => !/(^|\.)flashscore\.(com|ninja)$/.test(new URL(u).hostname), r => r.abort());
    // the page's live-push socket goes to another host the session proxy refuses: do not even attempt it
    await ctx.routeWebSocket(u => !/(^|\.)flashscore\.(com|ninja)$/.test(new URL(u).hostname), ws => ws.close());
    const p = await ctx.newPage();
    const files = []; let n = 0; const pending = [];
    p.on('response', r => {
      const u = r.url();
      if (!/flashscore\.ninja\/.*\/feed\//.test(u)) return;
      pending.push(r.text().then(t => {
        if (!t.includes('¬AD÷')) return;            // keep only blocks that carry events
        const f = `feed_${String(++n).padStart(2, '0')}.txt`;
        fs.writeFileSync(path.join(dir, f), t);
        files.push({ file: f, url: u, status: r.status(), bytes: Buffer.byteLength(t), sha256: crypto.createHash('sha256').update(t).digest('hex') });
      }).catch(() => {}));
    });
    const meta = { slug, url, retrieved_utc: new Date().toISOString(), user_agent: null, status: null, clicks: 0 };
    try {
      const resp = await p.goto(url, { waitUntil: 'domcontentloaded', timeout: 90000 });
      meta.status = resp.status(); meta.final_url = p.url();
      const html = await resp.text();
      fs.writeFileSync(path.join(dir, 'page.html'), html);
      meta.page_bytes = Buffer.byteLength(html); meta.page_sha256 = crypto.createHash('sha256').update(html).digest('hex');
      if (meta.status !== 200) throw new Error('HTTP ' + meta.status);
      meta.user_agent = await p.evaluate(() => navigator.userAgent);
      await p.waitForTimeout(3000);
      for (let i = 0; i < 400; i++) {
        const more = p.locator('button:has-text("Show more matches"), a:has-text("Show more matches")').first();
        if (!(await more.count()) || !(await more.isVisible())) break;
        const before = await p.locator('.event__match').count();
        // the site's "switch language version?" dialog (an ordinary UI prompt) can cover the button: dismiss it
        if (await p.locator('#langBoxModal dialog[open]').count()) { await p.keyboard.press('Escape'); await p.waitForTimeout(500); meta.lang_dialog_dismissed = true; }
        await more.scrollIntoViewIfNeeded(); await more.click({ timeout: 10000 });
        meta.clicks++;
        await p.waitForTimeout(2500);
        const after = await p.locator('.event__match').count();
        if (after === before) { await p.waitForTimeout(3000); if (await p.locator('.event__match').count() === before) { meta.stalled = true; break; } }
      }
      meta.dom_rows = await p.locator('.event__match').count();
    } catch (e) { meta.error = String(e.message).slice(0, 300); }
    await Promise.all(pending);
    meta.feeds = files;
    if (meta.status === 200 && !meta.error) fs.writeFileSync(path.join(dir, 'meta.json'), JSON.stringify(meta, null, 1));
    else fs.writeFileSync(path.join(dir, 'error.json'), JSON.stringify(meta, null, 1));
    console.log(slug, meta.status, 'clicks', meta.clicks, 'dom_rows', meta.dom_rows, 'feeds', files.length, meta.error || '', meta.stalled ? 'STALLED' : '');
    await p.close(); await ctx.close();
    if (meta.status === 403 || meta.status === 429) { console.log('STOP: host refused'); break; }
    await sleep(2000);
  }
  await b.close();
})();
