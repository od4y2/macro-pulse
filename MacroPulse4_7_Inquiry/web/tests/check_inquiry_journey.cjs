// Real local browser and public inputs only. One continuous trace per context.
const {chromium}=require('playwright-core'),fs=require('node:fs'),assert=require('node:assert/strict')
const [port,out,...cases]=process.argv.slice(2),base='http://127.0.0.1:'+port+'/'
const chart='?story=jobs&country=CHN&year=2023&jobEnd=2025&jobFollow=1'
const ask='为什么2023年中国青年失业率升了，总体却降了？'
fs.mkdirSync(out,{recursive:true})
assert(cases.length)
async function run(b,key){
 const touch=['mobile','demo'].includes(key),en=key==='desktop'
 const ctx=await b.newContext({viewport:touch?{width:390,height:844}:{width:1440,height:900},colorScheme:key==='mobile'?'dark':'light',locale:en?'en-US':'zh-CN',hasTouch:touch,isMobile:touch,serviceWorkers:'block',reducedMotion:'reduce'})
 if(en)await ctx.addInitScript(()=>localStorage.setItem('macropulse.locale.v1','en'))
 const p=await ctx.newPage(),g=s=>p.locator(s).first(),log=[],errors=[],calls=[]
 p.setDefaultTimeout(6000)
 const cdp=await ctx.newCDPSession(p)
 await cdp.send('Network.enable')
 await cdp.send('Network.setCacheDisabled',{cacheDisabled:true})
 await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:80,downloadThroughput:1500000,uploadThroughput:1500000})
 p.on('pageerror',e=>errors.push(e.message))
 p.on('request',req=>{const url=req.url();if(!url.startsWith(base)||req.method()!=='GET'||decodeURIComponent(url).includes(ask))errors.push('non-public request');if(url.includes('/api/'))calls.push(url.slice(base.length))})
 const trace=key==='mobile'||en
 if(trace)await ctx.tracing.start({screenshots:true,snapshots:true,sources:false})
 async function shot(name,selector,focus){
  await g(selector).waitFor()
  if(focus)await p.waitForFunction(s=>document.activeElement.matches(s),focus)
  const result=await p.evaluate(async selector=>{
   await new Promise(resolve=>requestAnimationFrame(resolve))
   const el=document.activeElement,r=el.getBoundingClientRect()
   return {url:location.search,y:scrollY,focus:el.id||el.className,visible:el.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2)),text:document.querySelector(selector).innerText,overflow:document.documentElement.scrollWidth-innerWidth}
  },selector)
  log.push({name,...result,requests:calls.length})
  if(touch)await p.waitForTimeout(220) // let the native tap highlight fade after the timed frame
  await p.screenshot({path:out+'/'+key+'-'+name+'.png'})
  if(['answer','proof','gap','restored-chart'].includes(name))fs.writeFileSync(out+'/'+key+'-'+name+'.aria',await p.locator('body').ariaSnapshot())
  assert(result.overflow<=1)
  if(focus)assert(result.visible,'focus covered')
  return result.text
 }
 const click=async s=>touch?g(s).tap():g(s).press('Enter')
 await p.addInitScript(()=>{
  window.steps=[]
  for(const event of ['click','input','popstate','keydown'])addEventListener(event,e=>{
   const goal=window.goal
   if(!goal||!e.isTrusted||(event==='keydown'&&e.key!=='Escape'))return
   window.goal=null
   const [selector,value]=goal,start=performance.now()
   function step(){
    const el=document.querySelector(selector)
    if(el?.getBoundingClientRect().height&&el.innerText.includes(value)&&el.checkVisibility()){
     window.steps.push([selector,value,performance.now()-start,event])
    }else if(performance.now()-start<6000)requestAnimationFrame(step)
   }
   requestAnimationFrame(step)
  },true)
 })
 async function measure(selector,value,action){
   const index=await p.evaluate(pair=>{window.goal=pair;return window.steps.length},[selector,value])
   await action()
   await p.waitForFunction(i=>window.steps.length>i,index)
 }
 try{
 const primary=key!=='locked'
 await p.goto(base+(primary?chart:chart.split('&jobFollow')[0]))
 await g('#jobCross').waitFor()
 const query=en?'Why did youth unemployment rise in China in 2023 while overall unemployment fell?':ask
 const input=g('dialog.search .input input')
 if(primary){
  await click('#study-ask')
  await measure('.inquiry','15.562%',()=>input.fill(query))
  await shot('answer','.inquiry')
  if(trace){
    await click('.inquiryProof summary')
    assert.match(await shot('inputs','.inquiryProof'),/SL.UEM.TOTL.ZS[\s\S]*SL.UEM.1524.ZS/)
    await click('.inquiryProof summary')
    await click('.askNext')
    await measure('.inquiry','1/10',()=>input.fill(en?'Which other countries did the same that year?':'同年还有哪些国家也这样？'))
    await shot('others','.inquiry')
  }
  if(key==='demo'){
   await click('.askNext');await measure('.inquiry','0.450',()=>input.fill('那2021年也是这样吗？'))
   assert.match(await shot('correction','.inquiry'),/总体降幅更大/)
   await measure('.inquiry','15.562%',()=>input.fill(query))
  }
  await measure('.crossCounts','1/10',()=>click('[data-inquiry][href*="match="]'))
 }else{
  await click('.yearGroups button:nth-child(2)')
  await measure('.crossCounts','1/10',()=>click('#jobCross'))
 }
 assert.match(await g('.crossCounts').innerText(),/1\/10/)
 await shot('pair','.crossCounts','.crossStudy h1')
 await measure('.crossCounts','3/10',()=>click('[data-mode=gap]'))
 await shot('gap','.crossStudy',touch?null:'[data-mode=gap]')
 await measure('.crossProof','6.020',()=>click('#cross-DEU'))
 assert.match(await shot('proof','.crossProof','.crossProof .panelHead button'),/3\.137%[\s\S]*3\.071%[\s\S]*6\.049%[\s\S]*6\.020%[\s\S]*0\.037/)
 if(!primary){
  await click('#study-DEU')
  await shot('deu','.storyFinding')
  await p.goBack()
  await shot('restored-dialog','.crossProof','#study-DEU')
 }
 if(touch)await click('.crossProof .panelHead button')
 else await p.keyboard.press('Escape')
 await shot('restored-list','.crossCounts','#cross-DEU')
 if(!touch)await p.keyboard.press('Escape')
 else await click('.crossStudy .crossTools button')
 if(primary){
  await shot('restored-question','.inquiry')
  assert.equal(await input.inputValue(),trace?(en?'Which other countries did the same that year?':'同年还有哪些国家也这样？'):query)
  await measure('#study-ask:focus','',()=>p.keyboard.press('Escape'))
 }
 await shot('restored-chart','.storyFinding',primary?'#study-ask':'#jobCross')
 assert.equal(p.url(),base+(primary?chart:chart.split('&jobFollow')[0]))
 if(!primary)assert.equal(await g('.yearGroups button:nth-child(2)').getAttribute('aria-pressed'),'true')
 assert.deepEqual(errors,[])
 console.log('PASS',key)
 }finally{
 await p.screenshot({path:out+'/'+key+'-last.png'})
 fs.writeFileSync(out+'/'+key+'.json',JSON.stringify({key,version:b.version(),port,log,errors,calls,timeline:await p.evaluate(()=>performance.getEntriesByType('resource').map(t=>[new URL(t.name).pathname,t.transferSize,t.startTime,t.responseEnd])),steps:await p.evaluate(()=>window.steps)},null,2))
 if(trace)await ctx.tracing.stop({path:out+'/'+key+'-trace.zip'})
 await ctx.close()
 }
}
;(async()=>{const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']});try{for(const key of cases)try{await run(b,key)}catch(e){console.error('FAIL',key,e);process.exitCode=1}}finally{await b.close()}})()
