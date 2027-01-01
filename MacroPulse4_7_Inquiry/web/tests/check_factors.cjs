// Run from web against an isolated workspace on the supplied loopback port.
const assert = require('node:assert/strict')
const {mkdir,readFile} = require('node:fs/promises')
const {resolve} = require('node:path')
const {chromium} = require('playwright-core')

const port = Number(process.argv[2])
assert.ok(Number.isInteger(port) && port>=1 && port<=65535,'Supply the workspace port')
const origin = 'http://127.0.0.1:'+port
const entry = origin+'/?page=research&guide=1&factors=1&country=USA&start=1992&end=2025'
const output = resolve('../logs/mp3',process.env.MP3_CANDIDATE==='1'?'P6':'.')
const desktop = {width:1440,height:900}
const firstWords = 'MP-PRIVATE-FIRST: Growth and jobs may diverge.'
const reviewWords = 'MP-PRIVATE-REVIEW: Recheck the revised growth figure.'
const privateText = /MP-PRIVATE-(?:FIRST|REVIEW)/
const weeklyKey = 'macropulse.weekly.v1'
const historyKey = 'macropulse.factor-history.v1'

function isFactors(raw) {
  const url = new URL(raw)
  return url.origin===origin&&url.pathname==='/api/research'&&url.searchParams.get('factors')==='1'
}

async function localPage(browser,options={},captured=null) {
  const context = await browser.newContext({
    serviceWorkers:'block',acceptDownloads:true,viewport:desktop,colorScheme:'light',...options,
  })
  const errors = []
  const requests = []
  let fixture = null
  const overview=new Map(captured)
  await context.route('**/*', route => {
    const request=route.request()
    const url=new URL(request.url())
    if(privateText.test(decodeURIComponent(url.href))||privateText.test(JSON.stringify(request.headers()))||
      privateText.test(request.postData()??'')){
      errors.push('Private judgment exposed to a request')
      return route.abort()
    }
    if(['about:','data:','blob:'].includes(url.protocol))return route.continue()
    if(url.origin!==origin || request.method()!=='GET'){
      errors.push(request.method()+' '+url.href)
      return route.abort()
    }
    // Once an artificial factor response is installed, pair it with the real
    // overview captured alongside its source. Another test may refresh the
    // service mid-journey. Never rewrite or relax the batch checks in the UI.
    if(url.pathname==='/api/overview'&&fixture&&overview.has(url.href)){
      return route.fulfill({json:overview.get(url.href)})
    }
    if(isFactors(url.href)){
      requests.push(url.searchParams)
      if(fixture)return route.fulfill(fixture)
    }
    return route.continue()
  })
  const page=await context.newPage()
  page.setDefaultTimeout(14000)
  page.on('pageerror',error=>errors.push(error.message))
  return {context,page,requests,errors,overview,mock:(body,status=200)=>{fixture={json:body,status}}}
}

async function response(page,action,code=200) {
  const pending=page.waitForResponse(r=>isFactors(r.url()))
  await action()
  const received=await pending
  assert.equal(received.status(),code)
  return received.json()
}

async function cleanShot(page,name) {
  await page.locator('.factorResults').waitFor()
  await page.evaluate(async()=>{
    await document.fonts.ready
    await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))
  })
  const [viewport,scroll]=await page.evaluate(()=>[
    document.documentElement.clientWidth,document.documentElement.scrollWidth,
  ])
  assert.ok(scroll<=viewport+1,`${name} overflow: ${scroll} > ${viewport}`)
  assert.equal(await page.locator('html').getAttribute('lang'),'zh-CN')
  assert.equal(await page.locator('.factorHistory').count(),0)
  await page.screenshot({path:resolve(output,name),animations:'disabled'})
  await page.locator('.factorResultsPlot').screenshot({path:resolve(output,'plot-'+name),animations:'disabled'})
}

async function download(page,selector) {
  const pending=page.waitForEvent('download')
  await page.locator(selector).click()
  const file=await pending
  return JSON.parse(await readFile(await file.path(),'utf8'))
}

function history(page) {
  return page.evaluate(key=>JSON.parse(localStorage.getItem(key)??'null'),historyKey)
}

function weekly(page) {
  return page.evaluate(key=>JSON.parse(localStorage.getItem(key)??'[]'),weeklyKey)
}

async function approve(page,correction=false) {
  const draft=page.locator('.weeklyDraft')
  await draft.waitFor()
  const approve=draft.getByRole('button',{name:'核准本机稿'})
  const check=draft.getByRole('checkbox',{name:'我已人工核对图表、来源版本和更正内容'})
  assert.ok(await approve.isDisabled())
  await draft.getByRole('spinbutton',{name:/查证/}).fill(correction?'9':'7')
  await draft.getByRole('spinbutton',{name:/写作/}).fill('4')
  await check.check()
  if(correction){
    assert.ok(await approve.isDisabled())
    await draft.getByRole('combobox',{name:'更正原因'}).selectOption('source_revision')
  }
  await approve.click()
  await page.waitForFunction(([key,count])=>
    JSON.parse(localStorage.getItem(key)??'[]').filter(row=>row.approvedAt).length===count,
  [weeklyKey,correction?2:1])
}

async function latest(page,status,code=200) {
  const result=await response(page,()=>page.locator('.factorLatest').click(),code)
  await page.locator(`.factorDiff[data-status="${status}"]`).waitFor()
  return result
}

function changedData(base){
  const revised=structuredClone(base)
  const row=revised.rows.at(-1)
  row.growth+=.375
  row.unemployment+=.125
  row.delta=row.unemployment-row.previous
  return revised
}

async function desktopJourney(browser) {
  const {context,page,requests,errors,mock,overview}=await localPage(browser)
  try{
    const overviewResponse=page.waitForResponse(r=>new URL(r.url()).pathname==='/api/overview')
    const real=await response(page,()=>page.goto(entry))
    const captured=await overviewResponse
    const snapshot=await captured.json()
    assert.equal(snapshot.batch_id,real.batch_id)
    overview.set(captured.url(),snapshot)
    assert.equal(real.schema,'mp-factors-1')
    assert.equal(real.id,'growth-jobs-1-USA-1992-2025')
    assert.ok(real.rows.length>2)
    await cleanShot(page,'B-desktop.png')

    await page.locator('.factorNote').fill(firstWords)
    await page.locator('.factorFollow').click()
    await page.locator('.factorHistory').waitFor()
    assert.equal((await history(page)).histories[0].original.note.text,firstWords)
    await page.reload()
    await page.locator('.factorHistory').waitFor()
    await approve(page)
    const [approved]=await weekly(page)
    assert.equal(approved.priorKey,null)
    assert.equal(approved.minutes.verification,7)
    assert.deepEqual(approved.run.rows.map(r=>r.year),real.rows.map(r=>r.year))

    const revised=changedData(real)
    mock(revised)
    await latest(page,'revision')
    await page.locator('.weeklyDraft .weeklyChanges').waitFor()
    assert.ok((await page.locator('.weeklyDraft .weeklyChanges').innerText()).includes(String(real.rows.at(-1).year)))
    assert.equal(await page.locator('.weeklyDraft a').getAttribute('href'),'#'+approved.key)
    await approve(page,true)
    const [stillOriginal,correction]=await weekly(page)
    assert.deepEqual(stillOriginal,approved)
    assert.equal(correction.priorKey,approved.key)
    assert.equal(correction.reason,'source_revision')
    assert.equal(correction.basis.rows.at(-1).growth,real.rows.at(-1).growth)
    assert.equal(correction.run.rows.at(-1).growth,revised.rows.at(-1).growth)
    assert.equal(await page.locator('.weeklyArchive').count(),2)
    const originalDraft=page.locator('#'+approved.key)
    await originalDraft.locator('summary').click()
    assert.match(await originalDraft.innerText(),/首次核准/)
    assert.equal(await originalDraft.getByRole('link',{name:'查看更正'}).getAttribute('href'),'#'+correction.key)

    await page.locator('.factorNote').fill(reviewWords)
    await page.locator('.factorConfirm').click()
    await page.waitForFunction(key=>JSON.parse(localStorage.getItem(key)??'null')?.histories[0]?.reviews.length===1,historyKey)
    const publicResult=await download(page,'.factorPublic')
    assert.equal(publicResult.schema,'mp-factors-1')
    assert.deepEqual(publicResult.rows,revised.rows)
    assert.doesNotMatch(JSON.stringify(publicResult),privateText)
    assert.ok(!Object.hasOwn(publicResult,'note')&&!Object.hasOwn(publicResult,'histories'))
    const privateResult=await download(page,'.factorPrivate')
    assert.equal(privateResult.schema,'mp-factor-history-private-1')
    assert.equal(privateResult.histories[0].original.note.text,firstWords)
    assert.equal(privateResult.histories[0].reviews[0].note.text,reviewWords)
    assert.deepEqual(privateResult.histories[0].original.run.rows,real.rows)

    await page.locator('.factorOriginal').click()
    await page.locator('.factorArchive').waitFor()
    assert.deepEqual((await history(page)).histories[0].original.run.rows,real.rows)
    // Once confirmed, the same revision is no longer a new change.
    await latest(page,'unchanged')
    mock({...revised,rows:revised.rows.slice(0,-1)})
    await latest(page,'missing')
    mock({error:'Synthetic local factor request failure'},503)
    await latest(page,'failed',503)
    assert.deepEqual(await history(page),privateResult)
    assert.deepEqual(await weekly(page),[approved,correction])
    assert.ok(requests.length>=6)
    for(const params of requests){
      assert.equal(params.get('country'),'USA')
      assert.equal(params.get('start'),'1992')
      assert.equal(params.get('end'),'2025')
    }
    assert.deepEqual(errors,[])
    return {real,overview}
  }finally{await context.close()}
}

async function newestJourney(browser,{real,overview}) {
  const {context,page,errors,mock}=await localPage(browser,{},overview)
  try{
    const rows=real.rows.slice(0,-1)
    const base={...real,rows}
    mock(base)
    await response(page,()=>page.goto(entry))
    await page.locator('.factorResults').waitFor()
    await page.locator('.factorFollow').click()
    await page.locator('.factorHistory').waitFor()
    const open=real.rows.at(-1).year
    const previous=rows.at(-1)
    mock({...real,rows:[...rows,{...previous,year:open}]})
    await latest(page,'flat')
    await page.locator('.factorNote').fill(reviewWords)
    await page.locator('.factorEditor').getByRole('button',{name:'保存本机草稿'}).click()
    await page.waitForFunction(key=>JSON.parse(localStorage.getItem(key)).histories[0].reviews[0]?.note?.draft===true,historyKey)
    await page.locator('.factorDiff[data-status=flat]').waitFor()
    await latest(page,'flat')
    mock({...real,rows:[...rows,{...previous,year:open,growth:previous.growth+.25}]})
    await latest(page,'new')
    assert.equal((await history(page)).histories[0].original.run.rows.length,rows.length)
    assert.deepEqual(errors,[])
  }finally{await context.close()}
}

async function deskJourney(browser){
  const {context,page,errors,requests}=await localPage(browser)
  try{
    await page.goto(entry+'&write=1')
    await page.locator('.factorNote').fill(firstWords)
    assert.equal(await page.locator('.factorResults').count(),0)
    await page.locator('.factorFollow').click()
    await page.locator('.factorResults').waitFor()
    assert.equal((await history(page)).histories[0].original.note.exposure,'first')
    await page.goto(origin+'/?page=overview&panel=desk')
    await page.locator('.deskNav button').nth(2).click()
    const before=requests.length
    await page.locator('.deskItem .deskPrimary').first().click()
    await page.locator('.factorArchive').waitFor()
    assert.match(await page.locator('.factorArchive').innerText(),/MP-PRIVATE-FIRST/)
    assert.equal(requests.length,before)
    await latest(page,'unchanged')
    assert.deepEqual(errors,[])
  }finally{await context.close()}
}

async function mobileShot(browser) {
  const {context,page,errors}=await localPage(browser,{
    viewport:{width:390,height:844},isMobile:true,hasTouch:true,locale:'zh-CN',
  })
  try{
    await response(page,()=>page.goto(entry))
    assert.ok(await page.evaluate(()=>navigator.maxTouchPoints>0))
    await cleanShot(page,'B-mobile.png')
    assert.deepEqual(errors,[])
  }finally{await context.close()}
}

;(async()=>{
  await mkdir(output,{recursive:true})
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{
    const results=await Promise.allSettled([desktopJourney(browser),mobileShot(browser)])
    for(const result of results)if(result.status==='rejected')throw result.reason
    await newestJourney(browser,results[0].value)
    await deskJourney(browser)
    console.log('Factors: two clean screenshots, private notes, local history, API changes, and first/revised weekly approval')
  }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
