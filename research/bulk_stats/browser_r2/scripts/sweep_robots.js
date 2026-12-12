// Reachability + robots.txt sweep through headless Chromium: ONE request per host (https://host/robots.txt), no other path.
// Hosts that fail with ERR_TUNNEL_CONNECTION_FAILED (proxy refusal) are recorded UNREACHABLE and never retried or worked around.
const { chromium } = require('playwright'); const fs=require('fs'), zlib=require('zlib'), path=require('path');
const ROOT=path.resolve(__dirname,'..'); const OUT=path.join(ROOT,'data','robots_sweep.csv'); const RAWD=path.join(ROOT,'raw','robots');
const SKIP=new Set(['foxsports.com','www.foxsports.com','www.atptour.com','www.footywire.com','en.tennistemple.com','www.hokej.cz']);
fs.mkdirSync(RAWD,{recursive:true});
const hosts=fs.readFileSync(process.argv[2],'utf8').split('\n').map(s=>s.trim()).filter(h=>h&&!SKIP.has(h));
const have=new Set(fs.existsSync(OUT)?fs.readFileSync(OUT,'utf8').split('\n').slice(1).map(l=>l.split(',')[0]):[]);
if(!fs.existsSync(OUT)) fs.writeFileSync(OUT,'host,outcome,http,content_type,bytes,looks_like_robots,fetched_at\n');
(async()=>{
  const b=await chromium.launch({args:['--no-sandbox']}); const ctx=await b.newContext();
  for(const h of hosts){ if(have.has(h)) continue;
    const p=await ctx.newPage(); let row;
    try{ const r=await p.goto('https://'+h+'/robots.txt',{timeout:20000,waitUntil:'domcontentloaded'}); const t=await r.text(); const ct=(r.headers()['content-type']||'').replace(/,/g,';');
      const st=r.status(); const looks=/^\s*(user-agent|#|sitemap|disallow|allow|crawl-delay)/im.test(t.slice(0,2000)) && !/<html/i.test(t.slice(0,500));
      if(t.length) fs.writeFileSync(path.join(RAWD,h+'.txt.gz'),zlib.gzipSync(t.slice(0,200000)));
      row=[h,'REACHED',st,ct,t.length,looks]; }
    catch(e){ const m=String(e.message); row=[h, /TUNNEL_CONNECTION_FAILED/.test(m)?'UNREACHABLE_PROXY_REFUSED':/ERR_NAME_NOT_RESOLVED/.test(m)?'NO_DNS':/Timeout/.test(m)?'TIMEOUT':'ERR:'+(m.match(/net::\w+/)||['other'])[0],'','','','']; }
    row.push(new Date().toISOString()); fs.appendFileSync(OUT,row.join(',')+'\n'); await p.close(); await new Promise(r=>setTimeout(r,1000));
  }
  await b.close(); console.log('SWEEP DONE');
})();
