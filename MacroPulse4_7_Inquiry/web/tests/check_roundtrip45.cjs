// The old app and data are replayed from the verified 4.4 build. Never contact 5458.
const {chromium}=require('playwright-core')
const fs=require('node:fs/promises')
const assert=require('node:assert/strict')
const path=require('node:path')
const out=process.argv[3],base='http://127.0.0.1:5459',old='http://127.0.0.1:5458'
assert.equal(process.argv[2],'5459')
const builds=path.resolve(__dirname,'../../../logs/mp4/online')
const site=path.join(builds,'build-btkatqc_/work/web/.cache/site')
const key='macropulse.personal.findings.v1',journal='/?page=research&journal=1'
const legacy='/?country=CHN&metric=unemployment_rate&range=10Y&page=comparison&peer=USA'
const fresh='/?page=comparison&country=CHN&metric=unemployment_rate&peer=USA&cmp_from=2016&cmp_through=2025&mp_v=1&mp_goal=mean&mp_time=calendar'
async function run(browser){
  const fixture=JSON.parse(await fs.readFile(path.join(builds,'build-mp45-stage/old-public.json'),'utf8'))
  const p=await browser.newPage({serviceWorkers:'block',viewport:{width:390,height:844},isMobile:true,hasTouch:true,reducedMotion:'reduce'})
  const errors=[]
  p.on('pageerror',e=>errors.push(e.message))
  p.setDefaultTimeout(8000)
  await p.route('**/*',r=>{
    const req=r.request(),u=new URL(req.url())
    if(req.method()!=='GET')return r.abort()
    if(u.origin===base)return r.continue()
    if(u.origin!==old)return r.abort()
    if(u.pathname.startsWith('/api/')){
      const data=u.pathname==='/api/overview'?fixture[u.searchParams.get('metric')]:u.pathname==='/api/comparison'?fixture.comparison:undefined
      if(!data){errors.push('unmapped '+u.pathname);return r.abort()}
      return r.fulfill({json:data,headers:{'X-MacroPulse-Batch':fixture.batch}})
    }
    if(u.pathname==='/'||/^\/(?:assets\/)?[A-Za-z0-9_.-]+\.(js|svg)$/.test(u.pathname))
      return r.fulfill({path:path.join(site,u.pathname==='/'?'index.html':u.pathname)})
    return r.abort()
  })
  const examine=async(origin,label,n,existing)=>{
    await p.goto(origin+journal)
    const saved=p.locator('.savedFinding')
    await saved.first().waitFor()
    assert.equal(await saved.count(),1)
    assert.ok((await saved.innerText()).includes(label))
    const raw=await p.evaluate(k=>localStorage.getItem(k),key)
    if(existing)assert.equal(raw,existing)
    const v=JSON.parse(raw)[0].versions
    assert.equal(v.length,1)
    assert.equal(v[0].evidence.data.total.n,n)
    assert.equal(v[0].evidence.data.stamp.batch,fixture.batch)
    await saved.locator('a[href*="page=comparison"]').first().tap()
    await p.locator('.finding41').waitFor()
    const text=await p.locator('.insightStamp').first().innerText()
    assert.ok(text.includes(n+' 期'),text)
    console.log(label,text.replaceAll('\n',' '),v[0].evidence.data.total.gap)
    return raw
  }
  const save=async(origin,label,n)=>{
    await p.goto(origin+(origin===old?legacy:fresh))
    await p.locator('.saveFinding').first().tap()
    const dialog=p.locator('dialog.judgment')
    await dialog.locator('[name=view]').fill(label)
    await dialog.locator('[name=condition]').fill('仅合成回退演练')
    await dialog.locator('button[type=submit]').tap()
    await dialog.waitFor({state:'hidden'})
    return examine(origin,label,n)
  }
  const current=await save(base,'新记录',10)
  const prior=await save(old,'旧记录',11)
  assert.notEqual(current,prior)
  await examine(base,'新记录',10,current)
  assert.deepEqual(errors,[])
  console.log('PASS 4.5 → isolated 4.4 → 4.5 with byte-identical new evidence, old requests intercepted')
}
;(async()=>{
  const b=await chromium.launch({channel:'chrome',headless:true})
  try{await run(b)}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
