// Compare two isolated origins using only the two synthetic records created here.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const [candidate,previous,dir]=process.argv.slice(2)
const root=port=>{
  assert.ok(/^\d{4,5}$/.test(port)&&+port<=65535)
  return 'http://127.0.0.1:'+port+'/'
}
const main=root(candidate),old=root(previous)
const names=['macropulse.personal.findings.v1','macropulse.personal.contrasts.v1']
const journal='?page=research&journal=1'
const sample='?page=comparison&country=CHN&peer=JPN&metric=cpi_inflation&cmp_from=2016&cmp_through=2025&mp_v=1&mp_time=calendar&mp_goal=mean'
const read=p=>p.evaluate(keys=>keys.map(k=>localStorage.getItem(k)),names)
;(async()=>{
 const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
 try{
   const page=async url=>{
     const p=await b.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true,serviceWorkers:'block'})
     p.setDefaultTimeout(6200)
     p.on('pageerror',e=>{throw e})
     await p.route('**/*',r=>r.request().method()==='GET'&&r.request().url().startsWith(url)?r.continue():r.abort())
     return p
   }
   const p=await page(main),q=await page(old)
   await p.goto(main+sample)
   for(const trial of [false,true]){
     if(trial)await p.locator('.tryYear').tap()
     await p.locator('.saveFinding').first().click()
     const d=p.locator('dialog.judgment')
     await d.locator('[name=view]').fill('Isolated rollback '+(trial?9:10))
     await d.getByRole('button',{name:trial?'另存为新研究':'确认保存',exact:true}).click()
     await d.waitFor({state:'hidden'})
   }
   const saved=await read(p)
   assert.deepEqual(saved.map(v=>JSON.parse(v)[0].versions[0].evidence.data.total.n),[10,9])
   await q.goto(old+sample)
   await q.locator('#cmp-finding').waitFor()
   await q.screenshot({path:dir+'/prior-mean-390.png'})
   await q.evaluate(([keys,values])=>keys.forEach((k,i)=>localStorage.setItem(k,values[i])),[names,saved])
   await q.goto(old+journal)
   await q.locator('.savedFinding').first().waitFor()
   assert.equal(await q.locator('.savedFinding').count(),1)
   await q.locator('.savedFinding a[href*="page=comparison"]').first().click()
   await q.locator('#cmp-finding').waitFor()
   const answer=await q.locator('#cmp-finding').innerText()
   assert.match(answer,/1.45%.*1.32%/s)
   assert.deepEqual(await read(q),saved)
   assert.deepEqual(await read(p),saved)
   await p.goto(main+journal)
   await p.waitForFunction(()=>document.querySelectorAll('.savedFinding').length===2)
   console.log('PASS prior binary reopens original n=10. Both local documents byte-identical. Candidate reopens n=10 and n=9.')
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
