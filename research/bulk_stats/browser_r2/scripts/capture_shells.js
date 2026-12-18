// One-off captures of rendered pages whose data lives on hosts the proxy refuses or the audit blocks (evidence of "empty shell").
// Only the page's own host is allowed in the browser; every other host is aborted (and listed in the note).
const { chromium } = require('playwright'); const fs=require('fs'),zlib=require('zlib'),path=require('path'),crypto=require('crypto');
const ROOT=path.resolve(__dirname,'..'); const RECEIPTS=path.join(ROOT,'RECEIPTS.csv');
const URLS=[
 'https://www.afl.com.au/aflw/fixture','https://www.afl.com.au/afl/matches','https://www.afl.com.au/aflw/matches','https://www.afl.com.au/aflw/ladder','https://www.afl.com.au/afl/ladder',
 'https://www.nhl.com/scores/2026-12-08','https://www.nhl.com/gamecenter/2025020001/boxscore','https://www.nhl.com/schedule','https://www.nhl.com/standings',
 'https://theahl.com/','https://theahl.com/stats/schedule','https://theahl.com/stats/daily-schedule','https://theahl.com/stats/standings','https://theahl.com/stats/player-stats',
 'https://www.nbl.com.au/fixture','https://lnb.fr/fr/calendar','https://www.wtatennis.com/scores'];
(async()=>{
  const b=await chromium.launch({args:['--no-sandbox']}); const ctx=await b.newContext(); const last={};
  for(const u of URLS){ const host=new URL(u).host; const w=(last[host]||0)+4000-Date.now(); if(w>0) await new Promise(r=>setTimeout(r,w)); last[host]=Date.now();
    const p=await ctx.newPage(); const ab={}; await p.route('**/*',r=>{const h=new URL(r.request().url()).host; h===host?r.continue():(ab[h]=(ab[h]||0)+1,r.abort());});
    let row;
    try{ const r=await p.goto(u,{timeout:45000,waitUntil:'networkidle'}); const st=r.status(); const html=await p.content();
      if(/Just a moment|cf-challenge/i.test(html.slice(0,20000))){ row=[u,host,st,0,'','', 'shell_probe','CHALLENGE']; }
      else { const gz=zlib.gzipSync(Buffer.from(html)); const rp=path.join(ROOT,'raw','shells',host,new URL(u).pathname.replace(/^\/+|\/+$/g,'').replace(/[^A-Za-z0-9._\-\/]/g,'_')||'index'); fs.mkdirSync(path.dirname(rp),{recursive:true}); fs.writeFileSync(rp+'.html.gz',gz);
        row=[u,host,st,gz.length,crypto.createHash('sha256').update(gz).digest('hex'),path.relative(ROOT,rp+'.html.gz'),'shell_probe','data hosts aborted: '+Object.keys(ab).join(' ')]; }
    }catch(e){ row=[u,host,'ERR',0,'','','shell_probe',String(e.message).split('\n')[0].slice(0,80)]; }
    fs.appendFileSync(RECEIPTS,[row[0],row[1],row[2],row[3],row[4],row[5],row[6],new Date().toISOString(),row[7].replace(/,/g,';')].join(',')+'\n'); console.log(row[2],u); await p.close();
  } await b.close(); console.log('SHELLS DONE');
})();
