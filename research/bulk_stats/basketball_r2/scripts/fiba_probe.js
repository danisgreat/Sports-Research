const { chromium } = require('playwright'); const fs=require('fs');
(async()=>{
  const u=process.argv[2]; const ALLOW=new Set(['www.fiba.basketball','digital-api.fiba.basketball']);
  const b=await chromium.launch({args:['--no-sandbox']}); const ctx=await b.newContext(); const p=await ctx.newPage();
  const ab={}, seen=[];
  await p.route('**/*',r=>{const h=new URL(r.request().url()).host; if(ALLOW.has(h)) r.continue(); else {ab[h]=(ab[h]||0)+1; r.abort();}});
  p.on('response',async r=>{const url=r.url(); if(new URL(url).host==='digital-api.fiba.basketball'){ let t=''; try{t=(await r.text()).slice(0,300);}catch(e){} seen.push([r.status(),url.slice(0,200),t]);}});
  const r=await p.goto(u,{timeout:60000,waitUntil:'networkidle'}); console.log('status',r.status());
  await new Promise(r=>setTimeout(r,3000));
  console.log('aborted',JSON.stringify(ab)); for(const s of seen) console.log(JSON.stringify(s));
  const txt=await p.evaluate(()=>document.body.innerText); console.log(txt.length, txt.slice(0,800).replace(/\n+/g,' | '));
  await b.close();
})();
