// V5. Supersedes check_detail board + board320 for the new default measure.
// Locally rederive ranks, coordinates and base changes from the pinned catalog.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const [port,out,...cases]=process.argv.slice(2)
assert.ok(/^\d{4,5}$/.test(port)&&+port<65536&&cases.length&&cases.every(s=>['desktop','phone','fallback','missing'].includes(s)))
const origin='http://127.0.0.1:'+port
fs.mkdirSync(out,{recursive:true})
const cpi='cpi_inflation',rate='policy_rate_international'
async function scenario(browser,task){
 const mobile=task==='phone'||task==='fallback',width=mobile?320:1470,height=mobile?680:765
 const q=task==='phone'?'':'?story=jobs&country=CHN&year=2023&jobEnd=2025&jobFollow=1'
 const page=await browser.newPage({serviceWorkers:'block',reducedMotion:'reduce',viewport:{width,height},locale:mobile?'en-US':'zh-CN',
   hasTouch:mobile,isMobile:mobile,colorScheme:mobile?'dark':'light'})
 const result={task,width,height,version:browser.version(),entry:q,cases:[],errors:[]}
 const at=sel=>page.locator(sel)
 const hit=async sel=>mobile?at(sel).tap():at(sel).press('Enter')
 const toolbar=at('.boardToolbar select'),metric=toolbar.first(),range=toolbar.last(),date=at('.boardOptions select').first(),
   order=at('.boardOptions select').last(),base=at('.boardBase select')
 const state=()=>Promise.all([metric,range,date,order,base].map(s=>s.inputValue()))
 page.setDefaultTimeout(6500)
 page.on('pageerror',e=>result.errors.push(e.message))
 let fault=task==='fallback'
 result.reads=[]
 if(mobile)await page.addInitScript(()=>localStorage.setItem('macropulse.locale.v1','en'))
 await page.route('**/*',async route=>{
   const r=route.request(),u=new URL(r.url())
   if(u.origin!==origin||r.method()!=='GET'){result.errors.push(u.pathname);return route.abort()}
   if(u.pathname==='/api/overview')result.reads.push(u.search)
   if(fault&&u.pathname==='/api/overview'&&result.reads.length===1){
     const response=await route.fetch()
     const json=await response.json()
     json.economies.find(e=>e.iso==='IND').cards.find(c=>c.indicator_id===rate).points=[]
     return route.fulfill({response,json})
   }
   if(fault&&u.pathname==='/api/overview'&&u.searchParams.get('metric')===rate){
     fault=false;return route.fulfill({status:503,json:{}})
   }
   return route.continue()
 })
 const catalog=()=>page.waitForResponse(r=>r.ok()&&new URL(r.url()).pathname==='/api/overview').then(r=>r.json())
 async function shot(key,selector){
   await page.evaluate(()=>document.fonts.ready)
   if(selector)await at(selector).evaluate(e=>e.scrollIntoView({block:'center'}))
   await page.screenshot({path:out+'/'+task+'-'+key+'.png',animations:'disabled'})
   const overflow=await page.evaluate(()=>[...document.querySelectorAll('html,body,.macroBoard,.boardGuide,.marketRow,.marketRow a,.tape,.quote,.boardRank')].filter(n=>n.clientWidth&&n.scrollWidth>n.clientWidth+2).map(n=>n.className||n.tagName))
   assert.deepEqual(overflow,[])
 }
 async function check(data,key){
   const [metric,span,period,sort,base]=await state()
   const values=Object.fromEntries(data.economies.map(e=>[e.iso,e.cards.find(c=>c.indicator_id===metric).points.find(p=>p.period===period)?.value??null]))
   const v=Object.values(values).filter(n=>n!=null)
   const lo=Math.min(0,...v),hi=Math.max(0,...v)
   const x=n=>100*(n-lo)/(hi-lo||1)
   const chart=await at('.boardRows a[id^=asset]').evaluateAll(links=>links.map(a=>({
     iso:a.id.slice(6),date:a.querySelector('time').dateTime,value:a.querySelector('b').innerText,
     rank:a.querySelector('.boardRank strong')?.innerText,change:a.querySelector('.change')?.innerText,
     gap:a.querySelector('.boardRank small')?.innerText,
     bars:[...a.querySelectorAll('.boardRank i')].map(e=>[parseFloat(e.style.left),parseFloat(e.style.width)||0]),
   })))
   result.cases.push({key,metric,span,period,sort,base,values,chart})
   assert.equal(chart.length,v.length)
   assert.equal(await at('.boardAbsent').count(),10-v.length)
   const close=(a,b,t=.0001)=>assert.ok(Math.abs(a-b)<t,a+' ≠ '+b)
   for(const {iso,date,value,rank,gap,bars} of chart){
     const n=values[iso],reference=values[base]
     assert.equal(date,period)
     close(parseFloat(value),n,.00501)
     assert.equal(rank,(v.filter(val=>val===n).length>1?(mobile?'Tie ':'并列 '):'')+'#'+(1+v.filter(val=>val>n).length))
     close(bars[0][0],Math.min(x(n),x(0)))
     close(bars[0][1],Math.abs(x(n)-x(0)))
     close(bars[1][0],x(0))
     if(reference!=null){
       close(bars[2][0],x(reference))
       if(iso!==base)close(parseFloat(gap.split(' ')[2].replace('−','-')),n-reference,.00501)
     }else assert.equal(bars.length,2)
   }
   if(sort==='low'||sort==='high')assert.deepEqual(chart.map(r=>values[r.iso]),v.toSorted((a,b)=>sort==='high'?b-a:a-b))
   if(sort==='rise'){
     const changes=chart.map(r=>parseFloat(r.change.replace('−','-')))
     assert.deepEqual(changes,changes.toSorted((a,b)=>b-a))
   }
   await shot(key,'.boardBase')
 }
 try{
   const initial=catalog()
   await page.goto(origin+'/'+q)
   const data=await initial
   result.batch=data.batch_id
   assert.equal(result.batch,'c30d501ea40978cd92beb2fb77a7de25ab43d91df350505d7e84438627533d80')
   await at('.topicTabs [aria-current=page]').waitFor()
   if(task==='missing'){
     await metric.selectOption(cpi)
     await date.selectOption('2025-01-01')
     const input=data.economies.find(e=>e.iso==='USA').cards.find(c=>c.indicator_id===cpi).points.find(p=>p.period==='2025-01-01')
     const absent=await at('.boardAbsent').innerText()
     const status=await at('#macro-board').innerText()
     result.cases.push({input,absent,status})
     await shot('source-null','.boardAbsent')
     await page.screenshot({path:out+'/missing-full.png',fullPage:true,timeout:20000})
     assert.equal(input.missing_reason,'wb_missing_value')
     assert.equal(input.value,null)
     assert.match(absent,/美国[\s\S]*缺测/)
     assert.match(status,/9\/10/)
   }else{
     assert.deepEqual(await state(),[await at('.storySheet').getAttribute('data-jobs-findings')?'unemployment_rate':cpi,'10Y','','default','CHN'])
     assert.equal(await at('.tape .quote:visible').count(),4)
     if(!mobile){
       await metric.selectOption(cpi)
       assert.match(await at('#macro-board').innerText(),/日期不同/)
       assert.equal(await at('.boardRows .marketSpark').count(),10)
       assert.equal(await at('.boardRank').count(),0)
       await shot('latest','.boardBase')
       await hit('.boardGuide button')
       assert.equal(await date.inputValue(),'2025-01-01')
       assert.equal(await at('#cross-USA').count(),0)
       await check(data,'inflation-2025')
       await date.selectOption('2024-01-01')
       await range.selectOption('5Y')
       await base.selectOption('JPN')
       await order.selectOption('rise')
       await check(data,'inflation-2024')
       const before=await state()
       assert.deepEqual(before,[cpi,'5Y','2024-01-01','rise','JPN'])
       await at('#cross-USA').evaluate(e=>e.scrollIntoView({block:'center'}))
       const top=await page.evaluate(()=>scrollY)
       await hit('#cross-USA')
       await at('.cmp-bars').first().waitFor()
       const params=new URL(page.url()).searchParams
       assert.deepEqual([params.get('country'),params.get('peer')],['JPN','USA'])
       assert.equal(JSON.parse(params.get('opt_basis')).period,'2024-01-01')
       assert.match(await at('.cmp-result').innerText(),/2024/)
       await shot('pair','.cmp-bars')
       await page.goBack()
       await at('#cross-USA:focus').waitFor()
       assert.deepEqual(await state(),before)
       const delta=await page.evaluate(t=>Math.abs(scrollY-t),top)
       result.restore={top,delta,focus:await page.evaluate(()=>document.activeElement?.id)}
       assert.ok(delta<5)
       await shot('return')
       await at('.feature .storyCountry select').first().selectOption('GBR')
       await page.waitForFunction(()=>new URL(location.href).searchParams.get('country')==='GBR')
       assert.deepEqual(await state(),before)
       await page.reload()
       assert.deepEqual(await state(),before)
       await hit('.boardGuide button')
       assert.equal(await at('.boardRank').count(),0)
       assert.equal(await date.inputValue(),'')
     }else if(task==='fallback'){
       await hit('.tape .marketLink')
       await at('#macro-board:focus').waitFor()
       await metric.selectOption(rate)
       const retry=at('.boardGuide button').first()
       await page.getByText('History unavailable',{exact:true}).waitFor()
       assert.equal(await retry.innerText(),'Retry')
       const request=catalog()
       await retry.tap()
       const dataset=await request
       assert.equal(dataset.batch_id,data.batch_id)
       result.injected='503 → Retry'
       await date.selectOption('2024-01-01')
       await check(dataset,'recovered')
     }else{
       await hit('.tape .marketLink')
       await at('#macro-board:focus').waitFor()
       await metric.selectOption(rate)
       const dataset=data
       await date.selectOption('2024-01-01')
       assert.equal(result.reads.length,1)
       await order.selectOption('low')
       assert.match(await at('#asset-JPN b').innerText(),/-0\.10/)
       assert.equal(await at('#asset-DEU').count(),0)
       assert.ok(await at('.boardAbsent').first().evaluate(n=>n.parentElement.clientHeight<=n.clientHeight+2))
       await check(dataset,'rates-negative')
       await date.selectOption('2023-01-01')
       await base.selectOption('DEU')
       await check(dataset,'rates-tie')
       assert.equal(await at('.matchMarket').count(),0)
       await shot('tie','#asset-GBR')
       await shot('markets','.tape')
       await hit('#ticker-'+rate)
       await page.waitForFunction(key=>new URL(location.href).searchParams.get('metric')===key,rate)
       await page.goBack()
       await at('#ticker-'+rate+':focus').waitFor()
       assert.deepEqual(await state(),[rate,'10Y','2023-01-01','low','DEU'])
     }
   }
   assert.deepEqual(result.errors,[])
   result.passed=true
   console.log(task,'PASS')
 }catch(e){
   result.failure=e.stack
   await page.screenshot({path:out+'/'+task+'-failure.png'})
   console.error(task,e)
   process.exitCode=1
 }finally{
   fs.writeFileSync(out+'/'+task+'.json',JSON.stringify(result,null,2))
   await page.close()
 }
}
;(async()=>{
 const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
 try{for(const task of cases)await scenario(browser,task)}finally{await browser.close()}
})()
