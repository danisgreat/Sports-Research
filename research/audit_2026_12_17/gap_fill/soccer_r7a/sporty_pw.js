const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const outdir = process.argv[2]; const url = process.argv[3]; const maxClicks = parseInt(process.argv[4]||'5');
  const browser = await chromium.launch({headless:true});
  const page = await browser.newPage();
  let n=0;
  page.on('response', async r => {
    const u=r.url();
    if (u.includes('sporty.com') && (u.includes('/api/')) ) {
      try { const b = await r.text(); n++; fs.writeFileSync(`${outdir}/api_${String(n).padStart(4,'0')}.json`, JSON.stringify({url:u,status:r.status(),body:b})); } catch(e){}
    }
  });
  await page.goto(url,{waitUntil:'networkidle',timeout:60000});
  for (let i=0;i<maxClicks;i++){
    const btn = page.getByText('Show More',{exact:true});
    if (await btn.count()===0) {console.log('no more button at',i); break;}
    await btn.first().click(); await page.waitForTimeout(2500);
  }
  fs.writeFileSync(`${outdir}/final.html`, await page.content());
  await browser.close(); console.log('api responses',n);
})();
