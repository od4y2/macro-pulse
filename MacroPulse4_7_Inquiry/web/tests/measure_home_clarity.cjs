const {chromium}=require('playwright-core')
const fs=require('node:fs'),assert=require('node:assert/strict')
const [port,dir]=process.argv.slice(2)
assert(/^[0-9]{4,5}$/.test(port))
const base='http://127.0.0.1:'+port+'/'
const expected={2025:[4.59,4.615,15.044,15.795],2023:[4.98,4.67,14.673,15.562]}
async function run(){
 const b=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
 try{
 console.log('Chrome',b.version(),port)
 fs.mkdirSync(dir,{recursive:true})
 for(const width of [390,1440]){
  const file=dir+'/home-'+width+'.json'
  const rows=fs.existsSync(file)?JSON.parse(fs.readFileSync(file)):[]
  while(rows.length<5){
   const c=await b.newContext({viewport:{width,height:width===390?844:900},hasTouch:width===390,serviceWorkers:'block'})
   const p=await c.newPage(),errors=[]
   p.setDefaultTimeout(7600)
   p.on('pageerror',e=>errors.push(e.message))
   p.on('request',r=>{if(!r.url().startsWith(base)||r.method()!=='GET')errors.push('outbound')})
   const session=await c.newCDPSession(p)
   await session.send('Network.enable')
 await session.send('Network.setCacheDisabled',{cacheDisabled:true})
   await session.send('Network.emulateNetworkConditions',{offline:false,latency:80,downloadThroughput:1500000,uploadThroughput:1500000})
   await p.addInitScript(expected=>{
     window.measure=(year,start)=>{
       const mark={}
       function check(){
         const value=s=>document.querySelector(s)
         const shown=e=>e&&e.getBoundingClientRect().height&&e.checkVisibility()
         const all=s=>Array.from(document.querySelectorAll(s))
         const heading=value('.storyFinding h1')
         const now=performance.now()-start
         if(shown(heading)&&heading.innerText.includes(year)&&heading.innerText.includes(year===2025?'均上升':'却上升'))mark.title??=now
         const rows=all('.jobRow span').slice(-4),chart=all('.magnitude button'),current=value('.magnitude button[aria-pressed=true]')
         const quotes=all('a.quote')
         if(value('.marketTitle')?.innerText.includes('CHN')&&quotes.every(shown)&&
           quotes.map(e=>e.querySelector('time').dateTime).join()==='2025-01-01,2025-01-01,2025-01-01,2026-11-01'&&
           quotes.map(e=>e.querySelector('b').innerText).join()==='4.96%,0.06%,4.615%,3.00%')mark.overview??=now
         if(rows.every(shown)&&rows.map(e=>parseFloat(e.innerText)).join()===expected[year].join())mark.rows??=now
         if(chart.length===10&&chart.every(shown)&&current?.getAttribute('aria-label')?.startsWith(year+' ')&&
            (year===2025||current.hasAttribute('data-split'))&&!value('.yearsPanel[aria-busy=true]'))mark.chart??=now
         if(mark.overview&&mark.title&&mark.rows&&mark.chart&&current?.querySelectorAll('i').length===2){
           mark.readable??=now
           if(shown(value('.storyAction[href*="laborYear='+year+'"]'))&&shown(value('.studySave'))){
             mark.confirmed=now
             const items=performance.getEntriesByType('resource').filter(r=>r.startTime>=start)
             mark.resources=items.map(e=>[new URL(e.name).pathname,e.transferSize,e.startTime,e.responseEnd])
             mark.calls=items.filter(r=>r.name.includes('/api/')).map(r=>[new URL(r.name).pathname+new URL(r.name).search,r.responseEnd-start])
             mark.bytes=items.reduce((a,e)=>a+e.transferSize,0)+(start?0:performance.getEntriesByType('navigation')[0].transferSize)
             mark.start=start
             window['done'+year]=mark
             return
           }
         }
         requestAnimationFrame(check)
       }
       requestAnimationFrame(check)
     }
     window.measure(2025,0)
   },expected)
   const response=()=>p.waitForResponse(r=>r.url().includes('/api/labor?')&&r.ok()).then(r=>r.json())
   const one=response()
   await p.goto(base,{waitUntil:'commit'})
   const record={}
   for(const year of [2025,2023]){
     const job=year===2025?one:response()
     if(year===2023)await p.evaluate(()=>{const t=performance.now();document.querySelector('.yearsAction').click();window.measure(2023,t)})
     await p.waitForFunction(y=>window['done'+y],year)
     const result=await job,r=await p.evaluate(y=>window['done'+y],year)
     assert.equal(result.year,year)
     assert.deepEqual(result.inputs.map(v=>v.value),expected[year])
     assert.equal(r.calls.length,year===2025?2:1)
     assert.equal(new Set(r.calls.map(t=>t[0])).size,r.calls.length)
     assert(!r.resources.some(([name])=>name.includes('/journal-')))
     record[year===2025?'home':'jump']=r
   }
   assert.deepEqual(errors,[])
   rows.push(record)
   fs.writeFileSync(file,JSON.stringify(rows,null,1))
   console.log(width,rows.length,record.home.readable,record.jump.readable)
   await c.close()
  }
 }
 }finally{await b.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
