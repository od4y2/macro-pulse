// Only a disposable loopback build. Both records are synthetic and remain in
// temporary contexts. Simulated old readings never modify the frozen server.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const path=require('node:path')
const port=Number(process.argv[2])
assert(Number.isInteger(port)&&port>1024&&port<65536&&port!==5458)
const base='http://127.0.0.1:'+port
const out=path.resolve(__dirname,'../../../evidence/MP4/4.5/experience-001')
const key='macropulse.personal.findings.v1',trial='macropulse.personal.contrasts.v1'
const secret='private-sentinel'
const findings=p=>p.locator('.storySheet .resumeFinding')
const home=async p=>{
  await p.goto(base+'/')
  await p.locator('.storySheet .topicTabs').waitFor()
}
const shot=(p,name)=>p.screenshot({path:path.join(out,'return-'+name+'.png')})
const selected=name=>process.argv.length===3||process.argv.slice(3).includes(name)
const errors=[]
async function profile(browser,width=390){
  const c=await browser.newContext({viewport:{width,height:width===390?844:900},hasTouch:width<500,
    isMobile:width<500,reducedMotion:'reduce',serviceWorkers:'block'})
  const p=await c.newPage()
  p.setDefaultTimeout(9000)
  p.on('pageerror',e=>errors.push(String(e).replaceAll(secret,'*').slice(0,100)))
  p.on('console',m=>{if(m.text().includes(secret))errors.push('private console')})
  await c.route('**/*',r=>{
    const req=r.request()
    if(new URL(req.url()).origin!==base||req.method()!=='GET'||
      (decodeURIComponent(req.url())+JSON.stringify(req.headers())).includes(secret)){
      errors.push('unapproved request')
      return r.abort()
    }
    return r.continue()
  })
  return p
}
async function inspect(p){
  const link=findings(p)
  await link.waitFor()
  assert.equal(await link.count(),1)
  const info=await link.evaluate(el=>({html:el.outerHTML,height:el.offsetHeight,overflow:el.scrollWidth-el.clientWidth}))
  assert(!info.html.includes(secret)&&!info.html.includes('data-finding'))
  assert(info.height>=44&&info.overflow<=1)
  return link.innerText()
}
async function run(browser){
  const {rateEvidence}=await import('../src/research/annualGap.ts')
  const p=await profile(browser,1440)
  const log=[]
  p.on('request',r=>log.push(new URL(r.url()).pathname))
  const pending=p.waitForResponse(r=>new URL(r.url()).pathname==='/api/overview')
  await home(p)
  const snapshot=await (await pending).json()
  const order=['CHN','JPN'],metric='cpi_inflation'
  const periods=Array.from({length:10},(_,i)=>String(i+2016))
  const cards=order.map(iso=>snapshot.economies.find(e=>e.iso===iso).cards.find(c=>c.indicator_id===metric))
  const cells=cards.map(c=>periods.map(y=>{
    const pt=c.points.find(x=>x.period.startsWith(y))
    return {value:pt.value,source:'World Bank '+pt.code,vintage:pt.vintage,evidence_label:pt.evidence_label}
  }))
  const window={from:'2016',through:'2025'}
  function fixture(kind){
    const rows=structuredClone(cells)
    if(kind==='old')rows[0][8].value-=.2
    const data=rateEvidence({countries:order,periods,cells:rows,frequency:'annual',raw_unit:cards[0].latest.unit,
      adjustments:[...new Set(cards.flatMap(c=>c.adjustments??[]))]},order,metric,{...snapshot,batch_id:'synthetic-old'},
      window,{intent:'mean',timeMode:'calendar',...kind==='trial'?{omit:'2016',sample:periods}:{}})
    assert.equal(data.total.n,kind==='trial'?9:10)
    return JSON.stringify([{id:secret+kind,versions:[{time:'2026-12-12T12:00:00Z',id:secret+'v1',parent:null,schema:2,
      question:secret+'question',view:secret+'view',condition:secret+'condition',action:'initial',track:false,
      evidence:{kind:'gap',data}}]}])
  }
  console.log('Chrome',browser.version(),'local frozen batch',snapshot.batch_id.slice(0,12),'port',port)
  if(selected('fresh')){
    assert.equal(await findings(p).count(),0)
    assert(!log.some(u=>u.match(/\/journal[-.]/i)))
    const blocked=await profile(browser)
    await blocked.addInitScript(()=>{
      Storage.prototype.setItem=()=>{throw new DOMException('Disabled','QuotaExceededError')}
    })
    await home(blocked)
    assert.equal(await findings(blocked).count(),0)
    await blocked.context().close()
    console.log('PASS first visit and blocked writes hide the link, no first-visit journal script')
  }
  if(selected('same')){
    const stored=fixture('same')
    await p.evaluate(([k,v])=>localStorage.setItem(k,v),[key,stored])
    log.length=0
    await home(p)
    assert.match(await inspect(p),/2016–2025[\s\S]*2026-12-12[\s\S]*均值[\s\S]*数据未变/)
    assert(!log.includes('/api/comparison'))
    assert.equal(await findings(p).evaluate(el=>new Set([...el.children].map(x=>Math.round(x.getBoundingClientRect().top))).size),1)
    await shot(p,'unchanged-1440')
    await findings(p).focus()
    await p.keyboard.press('Enter')
    await p.locator('.saveFinding').first().waitFor()
    const q=new URL(p.url()).searchParams
    assert.deepEqual(['country','peer','cmp_from','cmp_through','mp_goal','mp_time'].map(k=>q.get(k)),
      ['CHN','JPN','2016','2025','mean','calendar'])
    await p.goBack()
    await p.locator('.resumeFinding:focus').waitFor()
    assert.equal(await p.evaluate(k=>localStorage.getItem(k),key),stored)
    console.log('PASS 1440 one-line dated conclusion, no personal API, Enter restores filters, Back restores focus')
    await p.evaluate(()=>{Object.defineProperty(navigator,'onLine',{value:false,configurable:true});dispatchEvent(new Event('offline'))})
    await findings(p).filter({hasText:'离线'}).waitFor()
    assert.match(await findings(p).getAttribute('href'),/journal=1/)
    await p.evaluate(()=>{delete navigator.onLine;dispatchEvent(new Event('online'))})
    await findings(p).filter({hasText:'数据未变'}).waitFor()
    console.log('PASS offline event pauses, online event rechecks against the loaded snapshot')
  }
  if(selected('revised')){
    const mobile=await profile(browser)
    const stored=fixture('old')
    await mobile.addInitScript(([k,v])=>{
      if(!localStorage.getItem(k))localStorage.setItem(k,v)
    },[key,stored])
    await home(mobile)
    const label=await inspect(mobile)
    const a=cells[0][8].value
    assert(label.includes('2024 中国 修订 '+(a-.2).toFixed(2)+' → '+a.toFixed(2)+'%'))
    await shot(mobile,'revision-390')
    await findings(mobile).tap()
    const target=mobile.locator('.savedFinding:focus')
    await target.waitFor()
    assert.equal(await target.getAttribute('id'),'finding-'+secret+'old')
    assert.equal(mobile.url(),base+'/?page=research&journal=1')
    await target.getByText('待复查',{exact:true}).waitFor()
    await mobile.goBack()
    await mobile.locator('.resumeFinding:focus').waitFor()
    assert.equal(await mobile.evaluate(k=>localStorage.getItem(k),key),stored)
    console.log('PASS 390 revision shows the actual same-year difference, one tap opens the exact judgment, Back restores focus')
    await mobile.goto(base+'/?page=overview&panel=desk&country=USA')
    const reviews=mobile.locator('.deskNav [data-tab=alerts]')
    await reviews.locator('b').waitFor()
    assert.equal(await reviews.locator('b').innerText(),'1')
    await reviews.click()
    const content=mobile.locator('.deskBody .pendingFindings')
    await content.waitFor()
    assert(!(await content.evaluate(el=>el.outerHTML)).includes(secret))
    assert((await content.innerText()).includes('2024 中国 修订'))
    const filter=mobile.locator('.deskBody .deskCheck input[type=checkbox]').first()
    await filter.check()
    const original=content.locator('.findingReviewLink')
    const scroller=mobile.locator('.desk .dialogContent')
    await original.scrollIntoViewIfNeeded()
    const top=await scroller.evaluate(el=>el.scrollTop)
    await original.tap()
    await target.waitFor()
    await mobile.goBack()
    await mobile.locator('.desk .findingReviewLink:focus').waitFor()
    assert.equal(await reviews.getAttribute('aria-current'),'page')
    assert(await filter.isChecked())
    assert(Math.abs((await scroller.evaluate(el=>el.scrollTop))-top)<=4)
    console.log('PASS workspace Back restores Reviews, read filter, scroll and focus')
    await mobile.evaluate(()=>localStorage.setItem('macropulse.daily.read.v1','damaged'))
    await mobile.goto(base+'/?daily=1')
    const daily=mobile.locator('.daily .pendingFindings')
    await daily.waitFor()
    assert(!(await daily.evaluate(el=>el.outerHTML)).includes(secret))
    assert((await daily.innerText()).includes('2024 中国 修订'))
    assert.equal(await mobile.locator('[data-since]').count(),0)
    console.log('PASS Desk badge and Daily share the same reason, no public ID, broken reading marker adds no interval')
    await home(mobile)
    await findings(mobile).tap()
    const item=mobile.locator('.savedFinding').first()
    await item.getByRole('button',{name:'暂缓',exact:true}).tap()
    await item.getByText('已暂缓，仍可复查',{exact:true}).waitFor()
    await mobile.goBack()
    await mobile.locator('.topicTabs a[aria-current]:focus').waitFor()
    assert.equal(await findings(mobile).count(),0)
    await mobile.context().close()
    console.log('PASS deferred evidence stays in My judgments, Back focuses current topic with no repeated reminder')
  }
  if(selected('damaged')){
    const page=await profile(browser)
    const reading='macropulse.daily.read.v1',first='2026-12-19-122714-40c8d6'
    const calls=[]
    const stored=fixture('old')
    let damaged=false
    page.on('request',r=>calls.push(new URL(r.url()).pathname))
    await page.addInitScript(([k,v,anchor,date])=>{
      localStorage.setItem(k,v)
      localStorage.setItem(anchor,date)
    },[key,stored,reading,first])
    await page.route('**/api/**',async r=>{
      const url=new URL(r.request().url())
      if(url.origin!==base||r.request().method()!=='GET'||!['/api/daily','/api/overview'].includes(url.pathname))
        return r.fallback()
      const response=await r.fetch(),json=await response.json()
      if(url.pathname==='/api/overview'){
        json.cached=true
        return r.fulfill({json,headers:{'X-MacroPulse-Batch':'saved.'+json.batch_id}})
      }
      const prior=json.readings.find(x=>x.edition===first)
      if(prior){prior.incomplete=true;prior.changes=[];damaged=true}
      return r.fulfill({json})
    })
    await page.goto(base+'/?daily=1')
    await page.locator('.dailyPublicChanges[data-state=cached]').waitFor()
    assert(damaged)
    const update=await page.locator('[data-since]').innerText()
    assert.match(update,/上次原刊不完整，无法确认变化/)
    assert.doesNotMatch(update,/新增 0 · 修订 0/)
    const pending=page.locator('.pendingFindings a.findingReviewLink')
    assert.match(await pending.innerText(),/缓存.*无法核对.*|缓存.*暂无法核对/)
    assert.doesNotMatch(await pending.innerText(),/修订|数据未变/)
    await pending.tap()
    await page.locator('.savedFinding:focus').waitFor()
    assert.match(await page.locator('.savedFinding').innerText(),/离线时保留快照/)
    assert(!calls.some(q=>['/api/annual-baseline','/api/comparison'].includes(q)))
    assert.equal(await page.evaluate(k=>localStorage.getItem(k),key),stored)
    await page.context().close()
    console.log('PASS damaged previously read issue stays unknown, cached snapshot shows evidence only, no baseline or comparison request')
  }
  if(selected('trial')){
    const tablet=await profile(browser,320)
    await tablet.addInitScript(([k,v])=>{
      localStorage.setItem(k,v)
      localStorage.setItem('macropulse.locale.v1','en')
      localStorage.setItem('macropulse.theme.v1','dark')
    },[trial,fixture('trial')])
    await home(tablet)
    assert.match(await inspect(tablet),/2016–2025 except 2016[\s\S]*Checked, unchanged/)
    await shot(tablet,'trial-en-320')
    await findings(tablet).tap()
    await tablet.locator('.saveFinding').first().waitFor()
    const q=new URL(tablet.url()).searchParams
    assert.equal(q.get('mp_omit'),'2016')
    assert.equal(q.get('mp_sample'),periods.join())
    await tablet.context().close()
    console.log('PASS 320 English dark, trial-only storage reopens the same exclusion and all ten original members')
  }
  await p.context().close()
  assert.deepEqual(errors,[])
}
;(async()=>{
  const b=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{await run(b)}finally{await b.close()}
})().catch(e=>{console.error(String(e).replaceAll(secret,'*').slice(0,450),e.stack.split('\n').filter(l=>l.includes('check_return45')).slice(0,3),errors.slice(0,5));process.exitCode=1})
