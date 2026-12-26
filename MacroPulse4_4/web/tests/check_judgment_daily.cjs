// Run with the port of a local preview. No persistent browser profile or archive writes.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const {createHash}=require('node:crypto')
const port=process.argv[2]
assert.ok(process.argv.length===3 && /^\d{1,5}$/.test(port) && +port>=1 && +port<=65535,
  'Usage: node tests/check_judgment_daily.cjs <local-port>')
const origin='http://127.0.0.1:'+Number(port)
const edition='2026-12-19-122714-40c8d6'
const source=origin+'/?page=research&edition='+edition+'&idea=us-funding'
const journal=origin+'/?page=research&journal=1'
const claim='若只是利率整体调整，利差就不应持续扩大。'
const privateMarker='local-only-judgment-7fa1'
const storeKey='macropulse.personal.judgments.v1'

// Separate branches from the same real archived issue. All later decisions here
// are simulated server responses, never written to Daily or inferred by the UI.
function simulated(first,scenario) {
  const d=structuredClone(first)
  const t=d.timelines.find(t=>t.id==='us-funding' && t.edition===edition)
  const idea=d.links.find(i=>i.id===t.id)
  assert.deepEqual(t.test,{day:'2026-12-17',limit:9})
  const anchor=d.entries.find(e=>e.id==='nyfed:'+t.test.day)
  const revision=scenario==='revision',expired=scenario==='expired'
  const through=expired?'2026-12-27':'2026-12-23'
  d.latest=d.edition=through+'-120000-abcdef'
  d.cutoff=through+'T12:00:00+08:00'
  d.history.unshift({file:d.edition+'.html',label:'Synthetic review'})
  const days=(expired?[]:['18','21','22']).map(day=>{
    day='2026-12-'+day
    const id='nyfed:'+day
    d.entries.push({...anchor,id,day,period:day,published:'',version:'simulated-'+day,badge:'新增',
      values:{...anchor.values,tail:10,change:1,threshold:12}})
    return {id,day,tail:10,change:1}
  })
  if(revision){
    anchor.badge='修订'
    anchor.values.tail=11
    anchor.version='simulated-revision'
  }
  const state=revision?'待复核':expired?'已过期':'削弱'
  const evidence=[t.origin[0],anchor.id,...days.map(v=>v.id)]
  Object.assign(idea,{through,state,evidence,revised:revision,update:'Synthetic review'})
  t.editions.push(d.edition)
  t.reviews.push({edition:d.edition,through,cutoff:d.cutoff,state,archivedState:state,
    update:idea.update,archivedUpdate:idea.update,days,evidence,
    fingerprint:createHash('sha256').update(JSON.stringify([state,days])).digest('hex'),
    ...(revision||expired?{gap:scenario}:{})})
  return d
}

async function session(browser,storageState,latest) {
  const context=await browser.newContext({storageState,serviceWorkers:'block',locale:'zh-CN'})
  const errors=[]
  let checks=0
  await context.routeWebSocket('**/*',socket=>{
    errors.push('Unexpected WebSocket')
    return socket.close()
  })
  await context.route('**/*',async route=>{
    const request=route.request(),url=new URL(request.url())
    const payload=JSON.stringify([url.href,await request.allHeaders(),request.postData()])
    if(request.method()!=='GET' || url.origin!==origin || payload.includes(privateMarker)){
      errors.push('Unexpected request or private content on the network')
      return route.abort()
    }
    if(url.pathname==='/api/daily'&&!url.search){
      checks++
      if(latest)return route.fulfill({json:latest})
    } else if(url.pathname.startsWith('/api/') && url.pathname!=='/api/overview' &&
      url.pathname+url.search!=='/api/daily?edition='+edition){
      errors.push('Unexpected API '+url.pathname)
      return route.abort()
    }
    return route.continue()
  })
  const page=await context.newPage()
  page.setDefaultTimeout(12000)
  page.on('pageerror',e=>errors.push(e.message))
  page.on('response',r=>{if(r.status()>=400)errors.push([new URL(r.url()).pathname,r.status()])})
  page.on('console',msg=>{if(msg.text().includes(privateMarker))errors.push('Private text appeared in console')})
  const at=selector=>page.locator(selector)
  const button=name=>page.getByRole('button',{name,exact:true})
  const saved=()=>page.evaluate(key=>JSON.parse(localStorage.getItem(key))?.entries??[],storeKey)
  async function open(){
    await page.goto(journal)
    await at('.jEntry').waitFor()
    assert.equal(await at('.jEntry').count(),1)
    assert.equal(await at('.jCompare blockquote').first().innerText(),claim)
    assert.ok(!page.url().includes(privateMarker))
  }
  async function check(name='核对最新原刊'){
    const before=checks
    const response=page.waitForResponse(r=>r.url()===origin+'/api/daily')
    await button(name).click()
    assert.equal((await response).status(),200)
    await page.waitForFunction(()=>!document.querySelector('.jEntry button:disabled'))
    assert.equal(checks,before+1)
    assert.equal(await at('.jEntry [role=alert]').count(),0)
    return (await saved())[0]
  }
  async function close(){
    await context.close()
    assert.deepEqual(errors,[])
  }
  return {context,page,at,button,open,saved,check,close,checks:()=>checks}
}

async function journey(browser) {
  const user=await session(browser)
  const {page,at,button}=user
  const response=page.waitForResponse(r=>r.url()===origin+'/api/daily?edition='+edition)
  await page.goto(source)
  const first=await (await response).json()
  assert.equal(first.edition,edition)
  await button('写下判断').click()
  await at('.jAdvice').waitFor()
  assert.ok((await at('.jAdvice').innerText()).includes(claim))
  assert.match(await at('.jAdvice').innerText(),/0\/3/)
  const bind=page.getByRole('checkbox',{name:'我同意原命题，按原判据跟踪'})
  assert.equal(await bind.isChecked(),false)
  await bind.check()
  assert.equal(await at('textarea[name=judgment]').inputValue(),claim)
  assert.ok(!await at('textarea[name=judgment]').isEditable())
  await at('.jOptional summary').click()
  await at('textarea[name=reason]').fill(privateMarker+'-reason')
  assert.deepEqual(await user.saved(),[])
  await button('确认保存').click()
  await at('.jCompose [role=status]').filter({hasText:'已保存到我的判断'}).waitFor()
  await user.open()
  assert.equal(user.checks(),0)
  const [entry]=await user.saved()
  const [version]=entry.versions
  assert.equal(version.note.binding,'original')
  assert.equal(version.note.text,claim)
  assert.equal(version.packet.rule.edition,edition)
  assert.deepEqual(entry.events,[])
  const initialState=await user.context.storageState()
  for(let n=0;n<3;n++){
    if(n)await user.open()
    const result=await user.check()
    assert.equal(result.events.length,1)
    assert.equal(result.events[0].versionId,version.id)
    if(n)await page.getByText('同一份证据已记录。',{exact:true}).waitFor()
  }
  await at('.jEntry > details > summary').click()
  assert.equal(await at('.jVersion .jReceipt').count(),1)
  console.log('Archived claim saved, three real local checks, one receipt for v1')
  await user.close()

  for(const scenario of ['weaken','revision','expired']){
    const test=await session(browser,initialState,simulated(first,scenario))
    await test.open()
    assert.equal(test.checks(),0)
    assert.equal(await test.at('.jReceipt').count(),0)
    const result=await test.check()
    const [event]=result.events
    assert.equal(event.versionId,version.id)
    assert.equal(event.status,scenario==='weaken'?'ready':scenario)
    assert.equal(event.direction,scenario==='weaken'?'weaken':'none')
    const receipt=test.at('.jEntry > .jReceipt')
    if(scenario==='revision'){
      assert.match(await receipt.innerText(),/修订待核/)
      assert.match(event.evidence.join(),/tail 7.*→.*tail 11/)
    }else if(scenario==='expired'){
      assert.match(await receipt.innerText(),/已过期/)
    }else{
      assert.match(await receipt.innerText(),/削弱原推论.*原线 9 个基点/)
      assert.equal(event.evidence.length,3)
      assert.equal((await test.check()).events.length,1)
      await test.page.getByRole('link',{name:'回到原期'}).click()
      await test.button('写下判断').click()
      await test.at('.jAdvice').waitFor()
      assert.equal(test.page.url(),source)
      assert.match(await test.at('.jAdvice').innerText(),/0\/3/)
      assert.doesNotMatch(await test.at('.jCompose').innerText(),/2026-12-22|削弱原推论|3\/3/)
      assert.equal(test.checks(),2)
      await test.open()
      await test.button('写复盘').click()
      await test.button('修正').click()
      const newClaim='每天都走高 · '+privateMarker
      await test.at('textarea[name=revised]').fill(newClaim)
      await test.at('textarea[name=lesson]').fill(privateMarker+'-lesson')
      await test.button('保存复盘').click()
      await test.at('.jReflection').waitFor({state:'detached'})
      await test.open()
      assert.deepEqual(await test.at('.jCompare blockquote').allInnerTexts(),[claim,newClaim])
      assert.equal(await test.button('核对最新原刊').count(),0)
      assert.match(await test.at('.jEntry').innerText(),/手动回看/)
      assert.equal(await test.at('.jEntry > .jReceipt').count(),0)
      await test.at('.jEntry > details > summary').click()
      assert.equal(await test.at('.jVersion').count(),2)
      const revised=await test.check('仅核对旧版 · v1')
      assert.equal(revised.events.length,1)
      assert.deepEqual(revised.versions[0],version)
      assert.equal(revised.versions[1].note.binding,'manual')
      assert.equal(revised.versions[1].eventId,event.id)
      assert.equal(await test.at('.jVersion').first().locator('.jReceipt').count(),1)
      assert.equal(await test.at('.jVersion').last().locator('.jReceipt').count(),0)
    }
    await test.close()
    console.log('Isolated replay',scenario,'verified')
  }
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{await journey(browser)}finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
