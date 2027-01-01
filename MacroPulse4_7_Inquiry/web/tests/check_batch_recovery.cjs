// Faults and simulated rotations are scoped to disposable browser profiles.
// Never send a real refresh, archive or model request.
const assert=require('node:assert/strict')
const fs=require('node:fs')
const {chromium}=require('playwright-core')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<65536)
const base='http://127.0.0.1:'+port+'/'
const key='macropulse.personal.desk.v2'
const growth='?page=overview&country=USA&metric=gdp_real_growth'
async function check(browser,width){
  const ctx=await browser.newContext({viewport:{width,height:width===390?844:900},hasTouch:width===390,serviceWorkers:'block',locale:'zh-CN'})
  const errors=[],reads=[],queries=[]
  let mode='',batch=0,gate=null,attempts=0
  const raw=await (await ctx.request.get(base+'api/overview?metric=gdp_real_growth')).json()
  await ctx.route('**/*',async route=>{
    const request=route.request(),url=new URL(request.url())
    if(!request.url().startsWith(base)||request.method()!=='GET'){
      errors.push(request.method()+' '+url.pathname)
      return route.abort()
    }
    if(url.pathname==='/api/overview'){
      reads.push(url.searchParams.has('refresh'))
      if(mode==='offline')return route.abort('internetdisconnected')
      if(mode==='failed')return route.fulfill({status:503,json:{error:'Test failure'}})
      if(gate)await gate
      const json=structuredClone(raw)
      json.retrieved=new Date().toISOString()
      json.batch_id='local-'+batch
      if(mode==='missing')json.economies=json.economies.filter(e=>e.iso==='USA')
      if(mode==='unknown')for(const e of json.economies)e.cards.unshift({...e.cards[0],indicator_id:'future_indicator'})
      return route.fulfill({json})
    }
    if(url.pathname==='/api/labor'){
      queries.push([request.headers()['x-macropulse-batch'],url.searchParams.get('year')])
      if(mode==='conflict'||request.headers()['x-macropulse-batch']!=='local-'+batch){
        attempts++
        return route.fulfill({status:409,json:{error:'Changed batch'}})
      }
      const result=await route.fetch({headers:{'X-MacroPulse-Batch':raw.batch_id}})
      assert.equal(result.status(),200)
      return route.fulfill({json:{...await result.json(),batch_id:'local-'+batch}})
    }
    return route.continue()
  })
  const p=await ctx.newPage()
  p.on('pageerror',e=>errors.push(e.message))
  p.setDefaultTimeout(9000)
  const at=s=>p.locator(s).first()
  const btn=name=>p.getByRole('button',{name,exact:true})
  const read=()=>p.evaluate(k=>JSON.parse(localStorage.getItem(k))?.alerts,key)
  try{
    mode='unknown'
    await p.goto(base+growth.replace('USA','BRA'))
    await at('.lead .plot svg').waitFor()
    assert.match(await at('.countryName h1').innerText(),/巴西/)
    mode='missing'
    await at('.batchTools button[aria-busy]').click()
    await at('.notice[role=alert] h2').waitFor()
    assert.equal(await p.locator('button.export,.saveMetric,.countryName,.lead .plot').count(),0)
    await at('.notice[role=alert] button').click()
    await p.locator('dialog.country button').filter({hasText:'美国'}).first().click()
    assert.match(await at('.countryName h1').innerText(),/美国/)
    assert.ok(await at('.countryName .flag,.countryName .fi-us,.countryName img').count())
    assert.equal(new URL(p.url()).searchParams.get('country'),'USA')
    const [file]=await Promise.all([p.waitForEvent('download'),at('button.export').click()])
    assert.equal(file.suggestedFilename(),'USA-gdp_real_growth-10Y.csv')
    const csv=fs.readFileSync(await file.path(),'utf8').trim().split(/\r?\n/).slice(1)
    assert.ok(csv.length&&csv.every(r=>r.startsWith('"USA","gdp_real_growth"')))
    await at('.saveMetric').click()
    await at('.saveMetric[data-saved=true]').waitFor()
    assert.equal(await p.evaluate(k=>JSON.parse(localStorage.getItem(k)).indicators[0].country,key),'USA')
    console.log('PASS',width,'unknown card, unavailable economy, reselection, export and save')
    mode=''
    await p.goto(base+growth+'&panel=desk')
    await p.locator('.deskNav button').nth(1).click()
    await btn('移除').click()
    await at('.deskUndo').waitFor()
    await p.keyboard.press('Control+k')
    await at('dialog.search input').fill('CPI')
    await p.keyboard.press('Escape')
    await at('dialog.search').waitFor({state:'detached'})
    await at('.deskUndo button').click()
    await btn('开启复查').click()
    await p.locator('.deskNav button').nth(3).click()
    await p.waitForFunction(k=>!!JSON.parse(localStorage.getItem(k)).alerts.lastChecked,key)
    const before=await read()
    for(mode of ['failed','offline']){
      await btn('检查更新').click()
      await p.getByText(/未能读取最新指标/).waitFor()
      await btn('检查更新').waitFor()
      assert.deepEqual(await read(),before)
    }
    mode=''
    let release
    gate=new Promise(r=>{release=r})
    await btn('检查更新').click()
    await btn('检查中…').waitFor()
    assert.deepEqual(await read(),before)
    release()
    gate=null
    await p.waitForFunction(([k,t])=>JSON.parse(localStorage.getItem(k)).alerts.lastChecked>t,[key,before.lastChecked])
    const after=await read()
    await p.waitForTimeout(220)
    assert.deepEqual(await read(),after)
    console.log('PASS',width,'desk undo survives search, 503/offline/delayed check')
    await p.goto(base+'?story=jobs&country=CHN&year=2023')
    await at('.laborFigureValue').waitFor()
    const slider=p.getByRole('slider',{name:'选择结束年份'})
    const initial=reads.length
    batch++
    gate=new Promise(r=>{release=r})
    await Promise.all([p.waitForResponse(r=>r.status()===409),slider.press('ArrowLeft')])
    await slider.press('ArrowLeft')
    release()
    gate=null
    await at('.storyPlot[aria-busy=false] .laborFigureValue').waitFor()
    assert.deepEqual(queries.at(-1),['local-1','2021'])
    assert.deepEqual(reads.slice(initial),[false])
    mode='conflict'
    batch++
    const count=attempts
    await slider.press('ArrowLeft')
    await p.getByText(/数据批次再次变化/).waitFor()
    await p.waitForTimeout(200)
    assert.equal(attempts-count,2)
    assert.deepEqual(reads.slice(initial),[false,false])
    mode=''
    batch++
    await at('.notice[role=alert] button').click()
    await at('.laborFigureValue').waitFor()
    assert.deepEqual(queries.at(-1),['local-3','2020'])
    assert.deepEqual(reads.slice(initial),[false,false,true])
    assert.deepEqual(errors,[])
    console.log('PASS',width,'one read retry, latest year wins, repeated conflict stops, manual refresh')
  }finally{await ctx.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{for(const width of [390,1440])await check(browser,width)}
  finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
