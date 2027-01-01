// A result can be visible before it becomes the remembered return destination.
// Gate the network to prove the distinction without relying on sleep durations.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const {origin}=require('./continuity.cjs')
async function verify(browser){
  const page=await browser.newPage({serviceWorkers:'block',reducedMotion:'reduce'})
  page.setDefaultTimeout(8000)
  const errors=[],calls=[],pending=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.route('**/*',route=>{
    const req=route.request()
    if(new URL(req.url()).origin===origin&&req.method()==='GET')return route.continue()
    errors.push('Nonlocal or non-read request')
    return route.abort()
  })
  await page.route(origin+'/api/labor?**',async route=>{
    const year=new URL(route.request().url()).searchParams.get('year')
    calls.push(year)
    if(calls.length===1)return route.continue()
    const response=await route.fetch()
    const result=await response.json()
    if(year==='2021'){
      delete result.issues
      return route.fulfill({json:result})
    }
    await new Promise(release=>pending.push({result,release}))
    await route.fulfill({response}).catch(()=>{}) // May have been superseded.
  })
  const state=()=>page.evaluate(()=>({
    seen:localStorage.getItem('macropulse.seen.v1.CHN.2021–2022'),
    last:new URLSearchParams(sessionStorage.getItem('macropulse.lastStory.v1')).get('year'),
    values:[...document.querySelectorAll('.laborFigureValue')].map(e=>Number(e.innerText.replace('%','')))
  }))
  const status=page.locator('.storySheet small [role=status]')
  const answer=page.locator('.storyAnswer').first()
  async function shift(key,n){
    await page.locator('.laborFigureRange').press(key)
    const deadline=Date.now()+6500
    while(pending.length<n&&Date.now()<deadline)await new Promise(resolve=>setTimeout(resolve,10))
    assert.equal(pending.length,n)
    return pending[n-1]
  }
  try{
    await page.goto(origin+'/?story=jobs&country=CHN&year=2023')
    await answer.waitFor()
    assert.equal((await state()).seen,null)
    const first=await shift('ArrowLeft',1)
    await status.waitFor()
    const shown=await state()
    assert.ok(Number.isFinite(Date.parse(shown.seen)))
    assert.equal(shown.last,'2023')
    assert.deepEqual(shown.values,first.result.inputs.map(i=>Number(i.value.toFixed(3))))
    const back=await shift('ArrowRight',2)
    assert.equal(await answer.count(),0,'old selection was treated as re-confirmed')
    first.release()
    back.release()
    await answer.waitFor()
    assert.equal((await state()).last,'2023')
    const next=await shift('ArrowLeft',3)
    await status.waitFor()
    next.release()
    await status.waitFor({state:'detached'})
    assert.deepEqual(await state(),{...shown,last:'2022'})
    await page.locator('.laborFigureRange').press('ArrowLeft')
    await page.locator('.storyPlot [role=alert]').waitFor()
    assert.equal((await state()).last,'2022')
    assert.equal(await page.locator('.storyProof').count(),0)
    assert.deepEqual(calls,['2023','2022','2023','2022','2021'])
    assert.deepEqual(errors,[])
    console.log('PASS reading time, rapid reversal, confirmation, malformed 200, four ordered values')
  }finally{
    for(const gate of pending)gate.release()
    await page.close()
  }
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try{await verify(browser)}finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
