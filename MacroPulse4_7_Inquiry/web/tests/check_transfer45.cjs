// Run against a disposable candidate. The old port is always intercepted,
// never contacted, and every profile is ephemeral.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const fs=require('node:fs/promises')
const path=require('node:path')
const port=Number(process.argv[2])
assert(Number.isInteger(port)&&port>1024&&port<65536&&port!==5458)
const base='http://127.0.0.1:'+port
const old='http://127.0.0.1:5458/transfer'
const journal=base+'/?page=research&journal=1'
const findings='macropulse.personal.findings.v1',legacy='macropulse.personal.judgments.v1'
const token='LOCAL-ONLY-'+Math.random().toString(36).slice(2)
const question='中国和日本过去十年通胀率的平均值谁高？'
const errors=[]
const button=(p,name)=>p.getByRole('button',{name,exact:true})
const stored=(p,key=findings)=>p.evaluate(k=>JSON.parse(localStorage.getItem(k)),key)
const transfer=p=>p.locator('.localTransfer')
async function profile(b,width){
  const context=await b.newContext({viewport:{width,height:844},serviceWorkers:'block',acceptDownloads:true})
  const page=await context.newPage()
  page.setDefaultTimeout(10000)
  page.on('pageerror',()=>errors.push('page'))
  page.on('console',m=>{if(m.text().includes(token))errors.push('console')})
  await context.route('**/*',async r=>{
    const req=r.request(),url=new URL(req.url())
    if(url.href===old)return r.fulfill({path:path.join(__dirname,'../migration/migrate44.html'),contentType:'text/html;charset=utf-8'})
    if(url.protocol==='blob:')return r.continue()
    const contents=decodeURIComponent(req.url())+JSON.stringify(req.headers())+req.postData()
    if(url.origin!==base||contents.includes(token)||contents.includes(question)){
      errors.push('nonlocal or private request');return r.abort()
    }
    return r.continue()
  })
  return page
}
async function download(p,control,raw=false){
  const pending=p.waitForEvent('download')
  await control.click()
  const event=await pending
  const bytes=await fs.readFile(await event.path())
  return raw?bytes:JSON.parse(bytes.toString('utf8'))
}
async function save(p,mean){
  const target=base+'/?page=comparison&country=CHN&peer='+(mean?'JPN&metric=cpi_inflation':'USA&metric=unemployment_rate')+
    '&cmp_from=2016&cmp_through=2025&mp_v=1&mp_time=calendar&mp_goal='+(mean?'mean':'distance')
  await p.goto(target)
  // The parser is tested independently. Reproduce only its private navigation handoff.
  if(mean){
    await p.evaluate(text=>{
      const key='mp45.ask.123-456-789'
      sessionStorage.setItem(key,text)
      history.replaceState({...history.state,annualToken:key},'')
    },question)
    await p.reload()
  }
  await p.locator('.saveFinding').first().click()
  const dialog=p.locator('dialog.judgment')
  await dialog.locator('textarea[name=view]').fill(token)
  await dialog.locator('textarea[name=condition]').fill(token+'-manual')
  if(mean){
    await dialog.locator('[name=rolling]').check()
    await dialog.locator('[name=rank]').check()
  }else{
    await dialog.locator('[name=track]').check()
    await dialog.locator('select').selectOption('below')
    await dialog.locator('[name=below]').fill('0.30')
  }
  await button(dialog,'确认保存').click()
  await dialog.waitFor({state:'hidden'})
}
async function preview(p,data){
  const ui=transfer(p)
  await ui.locator('input[type=file]').setInputFiles({name:'local.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(data))})
  await ui.locator('.transferPreview').waitFor()
  return ui
}
async function exercise(b){
  const a=await profile(b,390),p=await profile(b,1440)
  await a.goto(base+'/?page=research&guide=1&topic=labor&country=CHN&draftYear=2023')
  await button(a,'我先判断').click()
  await a.locator('[name=judgment]').fill(token+'-legacy')
  await button(a,'保存初判并看分析').click()
  await a.locator('.jAdvice').waitFor()
  await save(a,true)
  await save(a,false)
  await a.goto(journal)
  const first=a.locator('.savedFinding').first()
  await button(first,'修订判断').click()
  await first.locator('[name=view]').fill(token+'-version')
  await button(first,'保存新版本').click()
  await first.getByText(/v2 · 修订/).waitFor()
  const rows=await stored(a),notes=await stored(a,legacy)
  assert.equal(rows.length,2)
  assert.equal(notes.entries.length,1)
  assert.equal(rows[1].versions[0].question,question)
  assert.equal(rows[1].versions[0].evidence.data.intent,'mean')
  assert.equal(rows[0].versions[1].below,.3)
  assert(rows[0].versions[1].event)
  assert(!(await a.locator('.savedFinding a').first().getAttribute('href')).includes(token))
  await transfer(a).locator('summary').click()
  await transfer(a).locator('input[type=checkbox]').first().waitFor()
  assert(await transfer(a).evaluate(el=>el.scrollWidth<=el.clientWidth+1))
  const dataOnly=await download(a,button(a,'导出迁移文件'))
  assert(!JSON.stringify(dataOnly).includes(token))
  assert.deepEqual(dataOnly.parts,{})
  await transfer(a).locator('input[type=checkbox]').first().check()
  const file=await download(a,button(a,'导出迁移文件'))
  assert.deepEqual(file.parts.findings,rows)
  assert.deepEqual(file.parts.legacy,notes)
  await p.goto(journal)
  await transfer(p).locator('summary').click()
  const ui=await preview(p,file)
  await button(ui,'取消').click()
  assert.equal(await stored(p),null)
  await preview(p,file)
  await button(ui,'仅恢复新增项').click()
  await ui.getByText(/已读回核对/).waitFor()
  await p.reload()
  await p.locator('.savedFinding').first().waitFor()
  assert.deepEqual(await stored(p),rows)
  assert.deepEqual(await stored(p,legacy),notes)
  await transfer(p).locator('summary').click()
  await preview(p,file)
  assert(await button(ui,'仅恢复新增项').isDisabled())
  await button(ui,'取消').click()
  const altered=structuredClone(file)
  altered.parts.findings[0].versions[0].view='changed'
  await preview(p,altered)
  assert.match(await ui.locator('.transferPreview').innerText(),/0 \/ 1 \/ 1 \/ 0/)
  assert.deepEqual(await stored(p),rows)
  await button(ui,'取消').click()
  // Build a 4.4 baseline and an acknowledged correction with the old calculation.
  // Only the intercepted, synthetic origin sees this private fixture.
  const source=await profile(b,320)
  const {rateEvidence}=await import('../../../MacroPulse4_4/web/src/research/annualGap.ts')
  const d=rows[0].versions[0].evidence.data
  const oldEvidence=initial=>{
    const matrix={countries:d.order,frequency:d.frequency,raw_unit:d.unit,adjustments:[d.adjustment],
      periods:d.rows.map(r=>r.year),cells:[0,1].map(i=>d.rows.map((r,j)=>({source:d.source,
        vintage:d.references[j].vintages[i],value:i?r.b:r.a+(initial&&r.year==='2024'?0.3:0)})))}
    const data=rateEvidence(matrix,d.order,d.metric,{batch_id:initial?'old':d.stamp.batch,
      revision:d.stamp.revision,retrieved:d.stamp.retrieved},d.window)
    assert(data.total)
    return {kind:'gap',data}
  }
  const draft={track:false,evidence:oldEvidence(true),view:token,condition:'',id:'initial-44',action:'initial',time:'2026-12-01T01:00:00.000Z'}
  const oldDecision={...draft,id:'ack-44',action:'maintain',event:d.stamp.batch+'/revised',
    reviewed:oldEvidence(false),time:'2026-12-02T01:00:00.000Z'}
  const original=[{id:'old-sample',versions:[draft,oldDecision]}]
  await source.goto(old)
  await source.evaluate(([k,v])=>localStorage.setItem(k,JSON.stringify(v)),[findings,original])
  await source.reload()
  await source.locator('input').check()
  const previous=await download(source,source.locator('button'))
  assert.deepEqual(await stored(source),original)
  assert.deepEqual(previous.parts.findings,original)
  await ui.locator('input[type=file]').setInputFiles({name:'invalid.json',mimeType:'application/json',
    buffer:Buffer.from(JSON.stringify({...previous,version:99}))})
  await ui.getByText(/文件损坏/).waitFor()
  assert.deepEqual(await stored(p),rows)
  await preview(p,previous)
  await p.evaluate(key=>{
    const set=Storage.prototype.setItem
    Storage.prototype.setItem=function(k,v){
      if(k===key)throw new DOMException('blocked','QuotaExceededError')
      return set.call(this,k,v)
    }
    window.restoreWrite=()=>{Storage.prototype.setItem=set}
  },findings)
  await button(ui,'仅恢复新增项').click()
  await ui.getByText(/未完成/).waitFor()
  assert.deepEqual(await stored(p),rows)
  await p.evaluate(()=>window.restoreWrite())
  await preview(p,previous)
  // Both tabs preview before either writes. Queue behind a real browser lock.
  const other=await p.context().newPage()
  other.on('pageerror',()=>errors.push('second tab'))
  await other.goto(journal)
  await transfer(other).locator('summary').click()
  await preview(other,previous)
  await p.evaluate(key=>new Promise(ready=>{
    navigator.locks.request(key,()=>new Promise(done=>{window.releaseTransfer=done;ready()}))
  }),findings)
  try{
    await Promise.all([p,other].map(x=>button(transfer(x),'仅恢复新增项').click()))
    await p.waitForFunction(async key=>(await navigator.locks.query()).pending.filter(l=>l.name===key).length===2,findings,{polling:50})
  }finally{await p.evaluate(()=>window.releaseTransfer())}
  const messages=await Promise.all([p,other].map(x=>transfer(x).getByRole('status').innerText()))
  assert.equal(messages.filter(t=>t.includes('未完成')).length,1)
  assert.equal(messages.filter(t=>t.includes('已读回核对')&&!t.includes('未完成')).length,1)
  assert.deepEqual(await stored(other),[...rows,...original])
  await other.close()
  await p.reload()
  const oldCard=p.locator('#finding-old-sample')
  await oldCard.getByText(/v2 · 保留/).waitFor()
  await oldCard.locator('.findingCheck').getByText(/历史值修订/).first().waitFor()
  assert.equal(await oldCard.getByText('待复查',{exact:true}).count(),0)
  assert.deepEqual(await stored(p),[...rows,...original])
  console.log('PASS 2 Chrome profiles + intercepted 4.4 origin, 4.4 two-version acknowledged revision, quota retry, two Web Lock contenders and one writer, conflicts, invalid file and private default')
  await reviewFromDaily(p,rows[1],[...rows,...original])
}
async function reviewFromDaily(p,sample,expected){
  const second=structuredClone(sample)
  second.id='parallel-review'
  second.versions[0].id='parallel-first'
  second.versions[0].view=token+'-other'
  expected=[...expected,second]
  await p.evaluate(([key,records])=>localStorage.setItem(key,JSON.stringify(records)),[findings,expected])
  const batch=sample.versions[0].evidence.data.stamp.batch
  await p.route('**/api/**',async route=>{
    const req=route.request(),url=new URL(req.url())
    if(!['/api/comparison','/api/overview'].includes(url.pathname))return route.fallback()
    const headers=req.headers()
    const text=decodeURIComponent(req.url())+JSON.stringify(headers)+req.postData()
    if(url.origin!==base||text.includes(token)||text.includes(question)){
      errors.push('private request in simulated revision');return route.abort()
    }
    if(headers['x-macropulse-batch'])headers['x-macropulse-batch']=batch
    const response=await route.fetch({headers})
    const data=await response.json()
    if(url.pathname==='/api/overview'){
      data.batch_id='e'.repeat(64)
      const card=data.economies.find(e=>e.iso==='CHN').cards.find(c=>c.indicator_id==='cpi_inflation')
      card.points.find(p=>p.period.startsWith('2024')).value+=.2
    }else if(data.countries?.[1]==='JPN'){
      data.cells[0][data.periods.findIndex(y=>y.startsWith('2024'))].value+=.2
    }
    return route.fulfill({response,json:data})
  })
  await p.evaluate(()=>localStorage.setItem('macropulse.daily.read.v1','2026-12-19-122714-40c8d6'))
  await p.setViewportSize({width:390,height:844})
  await p.goto(base+'/?daily=1')
  const tab=p.locator('.dailyTabs button').filter({hasText:'全部资料'})
  await tab.click()
  await p.locator('[data-since]').waitFor()
  const interval=await p.locator('[data-since]').innerText()
  const search=p.locator('.library input[type=search]'),filter=p.locator('.library select').first()
  await search.fill('SOFR')
  await filter.selectOption('美国')
  const links=p.locator('.pendingFindings a[data-finding]')
  const marker=await links.first().getAttribute('data-finding')
  const other=await links.last().getAttribute('data-finding')
  const jump=p.locator('.pendingFindings a[data-finding="'+marker+'"]')
  const target=p.locator('#finding-'+sample.id)
  assert.equal(await links.count(),2)
  assert(marker&&other&&marker!==other)
  assert(![marker,other].some(value=>[sample.id,second.id].includes(value)))
  for(const resolve of [false,true]){
    await jump.focus()
    const y=await jump.evaluate(el=>{el.scrollIntoView({block:'center',behavior:'instant'});return scrollY})
    assert(y>0)
    await p.keyboard.press('Enter')
    await p.locator('.savedFinding:focus').waitFor()
    assert.equal(await p.evaluate(()=>document.activeElement.id),'finding-'+sample.id)
    await target.getByText('待复查',{exact:true}).waitFor()
    assert((await target.innerText()).includes(question))
    assert.equal(p.url(),journal)
    if(resolve){
      await button(target,'保留原判').click()
      await target.getByText(/v2 · 保留/).waitFor()
    }else assert.deepEqual(await stored(p),expected)
    await p.goBack()
    await p.locator(resolve?'.dailyTabs button[aria-pressed=true]:focus':'.pendingFindings a:focus').waitFor()
    if(!resolve)assert.equal(await p.evaluate(()=>document.activeElement.dataset.finding),marker)
    const returned=await p.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done(scrollY)))))
    assert(Math.abs(returned-y)<=4,'Scroll '+y+' -> '+returned)
    console.log('PASS daily scroll',y,'->',returned,resolve?'active tab':'same judgment')
    assert.equal(await search.inputValue(),'SOFR')
    assert.equal(await filter.inputValue(),'美国')
    assert.equal(await p.locator('[data-since]').innerText(),interval,'read anchor restored')
    assert.equal(await jump.count(),resolve?0:1)
    assert.equal(await links.count(),resolve?1:2)
    assert.equal(await links.last().getAttribute('data-finding'),other)
  }
  console.log('PASS isolated revision, two pending judgments, return by ID and fallback tab, filters, no private egress')
  await p.goto(base+'/?page=overview&panel=desk&country=USA')
  await p.locator('.deskNav [data-tab=alerts]').click()
  const alerts=p.locator('.deskSection[aria-label="复查提醒"]')
  await alerts.locator('[data-finding="'+other+'"]').waitFor()
  assert.equal(await alerts.locator('[data-finding]').count(),1)
  assert.doesNotMatch(await alerts.innerText(),/暂无新的复查提醒|从跟踪项或收藏指标开启复查/)
  assert.deepEqual(errors,[])
  console.log('PASS workspace shows only the outstanding judgment without a contradictory empty state')
}
// Pipe the actual download to check_transfer45_webkit.swift without exposing
// its synthetic private fields in logs or retaining any browser profile.
async function exportOkun(browser){
  assert(!process.stdout.isTTY)
  const page=await profile(browser,1440)
  for(const year of [2015,1991]){
    await page.goto(base+'/?page=research&guide=1&country=DEU&okun=run&start='+year+'&end=2025')
    await page.locator('.okunStudy .saveFinding').click()
    const dialog=page.locator('dialog.judgment')
    await dialog.locator('[name=view]').fill(token+'-DEU-'+year)
    await button(dialog,'确认保存').click()
    await dialog.waitFor({state:'hidden'})
  }
  await page.goto(journal)
  const first=page.locator('.savedFinding').first()
  await button(first,'保留原判').click()
  await first.getByText(/v2 · 保留/).waitFor()
  const records=await stored(page)
  assert.equal(records.length,2)
  const [long,short]=records.map(e=>e.versions[0].evidence.data)
  assert.equal(short.n,10)
  assert.equal(short.status,'descriptive')
  assert.equal(long.status,'estimated')
  assert(Number.isFinite(long.diagnostics.se))
  await transfer(page).locator('summary').click()
  await transfer(page).locator('input[type=checkbox]').first().check()
  const raw=await download(page,button(page,'导出迁移文件'),true)
  assert.deepEqual(JSON.parse(raw.toString('utf8')).parts.findings,records)
  assert.deepEqual(errors,[])
  console.error('PASS Chrome DEU export. Descriptive n =',short.n,'estimated n =',long.n,'versions = 3')
  process.stdout.write(raw)
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome'})
  try{
    if(process.argv[3]==='okun-export')await exportOkun(browser)
    else if(process.argv[3]==='review-only'){
      const p=await profile(browser,390)
      await save(p,true)
      const rows=await stored(p)
      assert.equal(rows.length,1)
      await reviewFromDaily(p,rows[0],rows)
    }else await exercise(browser)
  }finally{await browser.close()}
})().catch(error=>{console.error(String(error).replaceAll(token,'[marker]').slice(0,460),error.stack.split('\n').filter(l=>l.includes('check_transfer45')).slice(0,3));process.exitCode=1})
