// Run from the isolated web tree. No application imports or personal storage.
const {chromium}=require('playwright-core'),fs=require('node:fs'),assert=require('node:assert/strict')
const [port,out,qa,...wanted]=process.argv.slice(2)
const root='http://127.0.0.1:'+port
const pin='c30d501ea40978cd92beb2fb77a7de25ab43d91df350505d7e84438627533d80'
const examples=fs.readFileSync(qa,'utf8').trim().split(/\r?\n/).slice(1).map(r=>r.split(','))
assert.ok(+port>=5500&&+port<65536&&out&&examples.length===20&&wanted.length)
fs.mkdirSync(out,{recursive:true})
const inputs=['U0','U1','Y0','Y1']
const codes=['SL.UEM.TOTL.ZS','SL.UEM.1524.ZS']
const scenarios=['2023','2025','target','missing','refMissing','onlyRef','empty','bad','matrix','tiny','pin','repeat','invalid']
function patch(key,b){
 const issues={}
 for(const [i,e] of b.economies.entries()){
  const cells=inputs.map((_,j)=>e.cards.find(c=>c.indicator_id===['unemployment_rate','youth_unemployment_rate'][j>>1]).points.find(p=>p.period===(2022+j%2)+'-01-01'))
  const y=cells[3]
  if((key==='missing'&&e.iso==='DEU')||(key==='refMissing'&&e.iso==='CHN')||(key==='onlyRef'&&e.iso!=='CHN')||key==='empty'){
    y.value=null;y.missing_reason='not available';issues[e.iso]='missing'
  }
  if(key==='bad'){
    const card=e.cards.find(c=>c.indicator_id==='youth_unemployment_rate')
    switch(e.iso){
    case 'BRA':y.evidence_label='synthetic';issues.BRA='source';break
    case 'DEU':y.batch_id='old';issues.DEU='batch';break
    case 'GBR':y.code=codes[0];issues.GBR='source';break
    case 'IND':y.frequency='monthly';issues.IND='source';break
    case 'JPN':y.country_iso3='KOR';issues.JPN='source';break
    case 'KOR':card.points.push({...y});issues.KOR='conflict';break
    case 'MEX':y.vintage='2025-12-22';issues.MEX='vintage';break
    case 'USA':y.value=102;issues.USA='source';break
    case 'ZAF':card.points.push({...y,value:44});issues.ZAF='conflict';break
    }
  }
  if(key==='matrix'||key==='tiny'){
    const values=key==='matrix'?(i<9?[4,3+Math.floor(i/3),10,9+i%3]:[4,5,5,4]):
      e.iso==='CHN'?[4,4.2,5.1,5.3]:e.iso==='DEU'?[4,4.2,5.1,5.3001]:[4,4,5,4.9999]
    cells.forEach((p,j)=>p.value=values[j])
  }
 }
 return issues
}
function parseCSV(bytes){
 const rows=bytes.trim().split(/\r?\n/).map(line=>line.slice(1,-1).split('","'))
 const header=rows.shift()
 return rows.map(values=>{
   assert.equal(header.length,values.length)
   return Object.fromEntries(header.map((name,i)=>[name,values[i]]))
 })
}
const convert=values=>values.map(v=>v===null||v===''?null:+v)
function expected(b,ref,year,mode,issues){
 const rows=b.economies.map(({iso,cards})=>{
  const values=inputs.map((_,j)=>cards.find(c=>c.indicator_id===['unemployment_rate','youth_unemployment_rate'][j>>1]).points.find(p=>p.period===(year-1+j%2)+'-01-01').value)
  if(issues[iso]&&issues[iso]!=='vintage')values[3]=null
  if(issues[iso])return {iso,values,changes:[null,null,null],issue:issues[iso]}
  const [u,U,y,Y]=values.map(v=>Math.round(v*1e5))
  const changes=[U-u,Y-y,Y-y-U+u].map(v=>v/1e5)
  return {iso,values,changes,signature:(mode==='pair'?changes.slice(0,2):changes.slice(2)).map(Math.sign).join('/')}
 })
 const reference=rows.find(r=>r.iso===ref)
 for(const r of rows)r.hit=reference.issue||r.issue?null:r.signature===reference.signature
 const rank=r=>r.iso===ref?0:r.hit?1:r.issue?3:2
 return rows.sort((a,b)=>rank(a)-rank(b)||a.iso.localeCompare(b.iso))
}
async function run(browser,key){
 assert.ok(scenarios.includes(key))
 const mobile=['2025','missing','refMissing','bad','matrix','target','tiny'].includes(key)
 const year=key==='2025'?2025:2023
 const en=['2025','bad','target','tiny','onlyRef','repeat'].includes(key)
 const width=mobile?en?320:390:1470,height=mobile?en?680:844:765
 const context=await browser.newContext({serviceWorkers:'block',locale:en?'en-US':'zh-CN',viewport:{width,height},
   isMobile:mobile,hasTouch:mobile,deviceScaleFactor:mobile?1:2,reducedMotion:'reduce',colorScheme:en?'dark':'light'})
 const page=await context.newPage()
 if(en)await page.addInitScript(()=>localStorage.setItem('macropulse.locale.v1','en'))
 const s={key,width,height,en,version:browser.version(),errors:[],requests:[],observations:[]}
 page.on('pageerror',e=>s.errors.push(e.message))
 page.setDefaultTimeout(6200)
 let batch,issues
 await page.route('**/*',async r=>{
   const req=r.request(),url=new URL(req.url())
   if(url.origin!==root||req.method()!=='GET'){s.errors.push(url.href);return r.abort()}
   if(url.pathname.startsWith('/api/'))s.requests.push(url.pathname+url.search)
   if(url.pathname!=='/api/overview')return r.continue()
   const response=await r.fetch()
   batch=await response.json()
   issues=patch(key,batch)
   if(['2023','2025','target','pin','repeat','invalid'].includes(key))return r.fulfill({response})
   return r.fulfill({response,json:batch})
 })
 const at=sel=>page.locator(sel)
 const click=async sel=>mobile?at(sel).tap():at(sel).press('Enter')
 const rows=()=>at('.crossRow').evaluateAll(list=>list.map(e=>({
   iso:e.id.slice(6),hit:e.dataset.match,label:e.ariaLabel,text:e.innerText,
   delta:[...e.children].slice(1,4).map(t=>t.lastChild.textContent.replace('−','-')).map(t=>t==='—'?null:+t)
 })))
 const shot=async id=>{
   await page.screenshot({path:out+'/'+key+'-'+id+'.png',animations:'disabled'})
   const overflow=await page.evaluate(()=>[...document.querySelectorAll('html, body, .crossStudy, .crossRow, .crossProof, .crossProof table, .crossProof .dialogContent')]
    .filter(e=>e.clientWidth&&e.scrollWidth>e.clientWidth+1).map(e=>[e.className||e.tagName,e.clientWidth,e.scrollWidth]))
   assert.deepEqual(overflow,[])
 }
 async function inspect(mode,id,ref='CHN',csv=true){
   await at('[data-mode='+mode+'][aria-pressed=true]').waitFor()
   const actual=await rows()
   const counts=await at('.crossCounts').innerText()
   const reading={mode,id,ref,counts,actual,focus:await page.evaluate(()=>document.activeElement?.outerHTML.slice(0,140)),link:page.url()}
   s.observations.push(reading)
   const original=expected(batch,ref,year,mode,issues)
   const members=original.filter(r=>r.hit)
   const n=original.filter(r=>!r.issue).length
   assert.equal(actual.length,original.length)
   assert.deepEqual(actual.map(r=>r.iso),original.map(r=>r.iso))
   if(!members.length)assert.doesNotMatch(counts,/\d+\/\d+/)
   else assert.ok(counts.includes(members.length+'/'+n),counts)
   for(const [i,r] of original.entries()){
     const row=actual[i]
     assert.equal(row.hit,r.hit===null?'na':String(r.hit))
     assert.deepEqual(row.delta,r.changes)
     assert.ok(row.label.includes(year+'')&&row.label.includes(en?'pp':'百分点')&&!/NaN|Infinity|undefined/.test(row.label))
     if(!r.issue&&['2023','2025'].includes(key)){
       const source=examples.find(line=>line[0]===r.iso&&+line[1]===year)
       assert.deepEqual([...r.values,...r.changes],convert(source.slice(2,9)))
     }
   }
   await shot(id)
   if(!csv)return
   const dl=page.waitForEvent('download')
   await click('.crossTools button:has-text("CSV")')
   const path=out+'/'+key+'-'+id+'.csv'
   await (await dl).saveAs(path)
   const records=parseCSV(fs.readFileSync(path,'utf8'))
   reading.download=path.split('/').at(-1)
   assert.equal(records.length,original.length)
   for(const [i,r] of original.entries()){
     const v=records[i]
     assert.deepEqual([v.country,v.reference,v.rule,v.version,v.provider,v.local_batch,v.retrieved_utc],[r.iso,ref,mode,'1','world_bank',pin,batch.retrieved])
     assert.deepEqual(convert([v.all,v.comparable,v.hits,v.match]),[original.length,n,members.length||null,r.hit===null?null:Number(r.hit)])
     assert.deepEqual(convert([v.dU_pp,v.dY_pp,v.dY_minus_dU_pp]),r.changes)
     for(const [j,p] of inputs.entries()){
       assert.equal(v[p+'_code'],codes[j>>1])
       assert.equal(+v[p+'_year'],year-1+j%2)
       assert.equal(convert([v[p+'_pct']])[0],r.values[j])
       const issue=r.issue&&(j===3||j===2&&r.issue==='vintage')?r.issue:''
       assert.equal(v[p+'_issue'],issue)
       if(!issue)assert.equal(v[p+'_vintage'],'2026-09-10')
     }
   }
 }
 try{
   const mode=['missing','bad','target','onlyRef','refMissing','empty','tiny'].includes(key)?'gap':'pair'
   const url=root+'/?story=jobs&country=CHN&year='+year+'&xv=1&match='+(key==='invalid'?'bad':mode)+'&xb='+
     (key==='pin'?'a'.repeat(64):pin)+(key==='target'?'&target=JPN':key==='repeat'?'&year=2023':'')
   await page.goto(url)
   await at('.crossStudy').waitFor()
   assert.equal(batch.batch_id,pin)
   if(['pin','repeat','invalid'].includes(key)){
     const warning=await at('.crossStudy[role=alert]').innerText()
     assert.equal(await at('.crossCounts').count(),0)
     s.observations.push({warning})
     if(key==='pin'){
       await click('.crossStudy a')
       await at('.crossCounts').waitFor()
       assert.ok(page.url().includes(pin))
     }
   }else{
     await inspect(mode,'initial','CHN',key!=='target')
     if(['2023','2025','matrix'].includes(key)){
       await click('[data-mode=gap]')
       await inspect('gap','gap')
       const message=s.observations.at(-1).counts
       if(key==='2023')assert.match(message,/加入.*德国.*英国/)
       if(key==='2025')assert.match(message,/In .*Japan.*Korea.*Out .*Germany.*United Kingdom/s)
       if(key!=='matrix'){
         await click('[data-mode=pair]')
         await inspect('pair','restore','CHN',false)
         const reverse=s.observations.at(-1).counts
         if(key==='2025')assert.match(reverse,/In .*Germany.*United Kingdom.*Out .*Japan.*Korea/s)
         if(key==='2023'){
           await at('.crossTools select').first().selectOption('DEU')
           await inspect('pair','germany','DEU')
         }
       }
     }
     if(['target','missing','refMissing','tiny'].includes(key)){
       await click(key==='target'?'#crossTarget':key==='refMissing'?'#cross-CHN':'#cross-DEU')
       const proof=await at('.crossProof').innerText()
       s.observations.push({proof})
       await shot('proof')
       if(key==='target')assert.match(proof,/4.116%[\s\S]*−0.304/)
       if(key==='tiny')assert.match(proof,/5.3001%[\s\S]*0.0001/)
       if(key==='missing'||key==='refMissing')assert.match(proof,/缺值/)
       if(key==='refMissing'){
         await page.keyboard.press('Escape')
         await at('.crossProof').waitFor({state:'hidden'})
         await click('.crossStudy button:has-text("最近可比年")')
         await at('.crossCounts').waitFor()
         assert.ok(page.url().includes('year=2022'))
       }
     }
   }
   assert.deepEqual(s.errors,[])
   assert.ok(s.observations.length)
   assert.equal(s.requests.length,1,s.requests.join(','))
   console.log('PASS',key,s.observations.map(o=>o.id||'detail/notice').join(' '),s.requests)
 }catch(e){
   s.failure=String(e.stack)
   await page.screenshot({path:out+'/'+key+'-first-failure.png'})
   throw e
 }finally{
   fs.writeFileSync(out+'/'+key+'.json',JSON.stringify(s,null,2))
   await context.close()
 }
}
;(async()=>{
 const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
 try{
   for(const key of wanted.includes('all')?scenarios:wanted){
     try{await run(browser,key)}catch(e){console.error('FAIL',key,e);process.exitCode=1}
   }
 }finally{await browser.close()}
})()
