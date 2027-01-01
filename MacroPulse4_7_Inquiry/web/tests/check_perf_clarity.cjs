const {chromium}=require('playwright-core')
const fs=require('node:fs'),assert=require('node:assert/strict')
const kind='all'
const target=process.argv[2]||'5459'
assert.ok(/^\d+$/.test(target)&&Number(target)>1024&&Number(target)<65536&&target!=='5458')
const ports=[target]
const output={[target]:'timing'}
const paths={pair:'/?country=CHN&metric=unemployment_rate&range=10Y&page=comparison&peer=USA',jobs:'/?story=jobs&country=CHN&year=2023',lab:'/?page=research&guide=1&country=CHN&peer=USA&plan=economies&measure=unemployment_rate&from=2015&through=2025'}
async function run(){
 const b=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
 try{
 console.log('Chrome',b.version())
 for(const width of [390,1440]){
 const results={[target]:[]}
 for(let i=0;i<(kind==='smoke'?1:5);i++){
 for(const port of (i+(width===390?0:1))%2?[...ports].reverse():ports){
 const times=results[port],origin='http://127.0.0.1:'+port,dir=process.argv[3]+'/'+output[port]
 fs.mkdirSync(dir,{recursive:true})
 const record=dir+'/perf-'+width+'.json'
 if(i===0&&fs.existsSync(record))times.push(...JSON.parse(fs.readFileSync(record,'utf8')))
 if(times.length>i){
   assert.equal(times[i].cold.length,2)
   assert.equal(new Set(times[i].cold).size,2)
   assert.equal(times[i].requests.length,1)
   console.log('verified saved sample',width,i,port)
   continue
 }
 assert.equal(times.length,i)
 console.log('sample',width,i,port)
 const c=await b.newContext({viewport:{width,height:width===390?844:900},hasTouch:width===390,serviceWorkers:'block'})
 const page=await c.newPage()
 page.setDefaultTimeout(8000)
 const errors=[],calls=[]
 page.on('pageerror',e=>errors.push(e.message))
 page.on('request',r=>{if(r.url().includes('/api/'))calls.push(r.url().split(origin)[1])})
 const session=await c.newCDPSession(page)
 await session.send('Network.enable')
 await session.send('Network.setCacheDisabled',{cacheDisabled:true})
 await session.send('Network.emulateNetworkConditions',{offline:false,latency:80,downloadThroughput:1500000,uploadThroughput:1500000})
 await page.addInitScript(()=>{
   const observer=new MutationObserver(()=>{
     const title=document.querySelector('.economyAnswer h3, .finding41 h3')
     if(!title)return
     observer.disconnect()
     requestAnimationFrame(function check(){
       if(title.isConnected&&title.getBoundingClientRect().height&&title.checkVisibility())performance.mark('answerVisible')
       else requestAnimationFrame(check)
     })
   })
   observer.observe(document,{childList:true,subtree:true})
 })
 await page.goto(origin+paths.pair,{waitUntil:'commit'})
 await page.locator('.economyAnswer h3, .finding41 h3').first().waitFor()
 const ms=await page.evaluate(()=>performance.now())
 await page.waitForFunction(()=>performance.getEntriesByName('answerVisible').length>0)
 const frame=await page.evaluate(()=>performance.getEntriesByName('answerVisible')[0].startTime)
 const primary=await page.locator('.economyAnswer h3, .finding41 h3').first().innerText()
 assert(primary.trim()&&!primary.includes('加载'))

 const cold=[...calls];calls.length=0
 const capture=async k=>{
  await page.evaluate(async()=>{await document.fonts.ready;await new Promise(d=>requestAnimationFrame(()=>requestAnimationFrame(d)))})
  await page.screenshot({path:dir+'/'+k+'-'+width+'.png'})
  const body=await page.locator('body').innerText()
  fs.writeFileSync(dir+'/'+k+'-'+width+'.txt',body)
  console.log(k,width,body.slice(0,415).replaceAll('\n',' '))
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 }
 if(!i)await capture('pair')
 const transfer=await page.evaluate(()=>[...performance.getEntriesByType('navigation'),...performance.getEntriesByType('resource')].map(r=>({name:new URL(r.name).pathname,bytes:r.transferSize,encoded:r.encodedBodySize,finished:r.responseEnd})).filter(r=>r.finished>0))
 fs.writeFileSync(dir+'/transfer-'+width+'-'+i+'.json',JSON.stringify(transfer))
 await page.goto(origin+paths.jobs)
 await page.waitForSelector('.storyAction[href*="laborYear=2023"]')
 if(!i)await capture('jobs')
 calls.length=0
 const confirmed=page.waitForResponse(r=>{const u=new URL(r.url());return u.pathname==='/api/labor'&&u.searchParams.get('year')==='2022'})
 const {hot,shown,start}=await page.evaluate(async()=>{
   const read=()=>document.querySelector('.storyAnswer')?.innerText
   const old=read(), start=performance.now()
   document.querySelector('.yearButtons button').click()
   return await new Promise((resolve,reject)=>{
    function next(){
      if(performance.now()-start>6000)return reject('hot switch timed out')
      const rows=Array.from(document.querySelectorAll('.jobRow span')).slice(-4)
      const changes=Array.from(document.querySelectorAll('.jobRow strong'))
      const title=document.querySelector('.storyFinding h1')
      if(read()!==old&&title?.innerText.includes('2022')&&title.innerText.includes('均上升')&&
        [title,...rows,...changes].every(e=>e.getBoundingClientRect().height&&e.checkVisibility())&&
        rows.map(e=>parseFloat(e.innerText)).join()==='4.55,4.98,12.404,14.673'&&changes.map(e=>e.innerText).join()==='↑ 0.430,↑ 2.269'&&
        document.querySelector('.storyPlot[aria-busy="false"]')&&document.querySelectorAll('.laborFigureValue').length===4)
        return resolve({hot:performance.now()-start,start,shown:[...document.querySelectorAll('.laborFigureValue')].map(e=>e.innerText)})
      requestAnimationFrame(next)
    }
    next()
   })
 })
 const result=await (await confirmed).json()
 await page.waitForFunction(()=>!!document.querySelector('.storyAction[href*="laborYear=2022"]')&&!document.querySelector('.storyMeta button:disabled'))
 const confirmation=await page.evaluate(()=>({at:performance.now(),values:[...document.querySelectorAll('.laborFigureValue')].map(e=>e.innerText)}))
 assert.equal(result.year,2022);assert.equal(result.country,'CHN');assert.equal(shown.length,4)
 assert.deepEqual(confirmation.values,shown)
 assert.deepEqual(shown.map(t=>Number(t.replace(/[^0-9.]/g,''))),result.inputs.map(i=>Number(i.value.toFixed(3))))
 const api=await page.evaluate(start=>performance.getEntriesByType('resource').findLast(r=>r.name.includes('year=2022')).responseEnd-start,start)
 times.push({ms,frame,hot,primary,api,confirmed:confirmation.at-start,shown,cold,requests:calls.slice()})
 fs.writeFileSync(dir+'/perf-'+width+'.json',JSON.stringify(times,null,2))
 assert.deepEqual(errors,[])
 assert.equal(new Set(cold).size,2)
 assert.equal(cold.length,2)
 assert.equal(times.at(-1).requests.length,1)
 await c.close()
 }
 }
 for(const port of ports) console.log(width,port,results[port].map(x=>[x.ms,x.hot,x.cold.length,x.requests.length]))
 }
 }finally{await b.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
