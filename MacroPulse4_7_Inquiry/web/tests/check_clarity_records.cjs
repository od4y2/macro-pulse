// Isolated same-browser test of cross-tab writes and the subsequent public revision.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const path=require('node:path')
const port=+process.argv[2]
assert(port>=5460&&port<=65535)
const after='http://127.0.0.1:'+port
const t1='/?story=prices&country=DEU&year=2020&topicEnd=2022'
const folder=path.resolve(process.argv[3])
const key='macropulse.personal.studies.v1'
const privateMarker='test-value-'+Math.random().toString(36).slice(2)
const args=process.argv.slice(4),selected=s=>args.includes(s)
assert(args.length&&args.every(k=>['single','two','daily','blocked','english'].includes(k)))
assert(!folder.includes('4.5/')&&require('node:fs').statSync(folder).isDirectory())
const errors=[]
let revise=false,unavailable=false
let calls=[]
async function context(browser,url=after){
  const c=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true,colorScheme:'light',
    locale:'zh-CN',serviceWorkers:'block',reducedMotion:'reduce'})
  c.on('page',p=>{
    p.setDefaultTimeout(7000)
    p.on('pageerror',()=>errors.push('page error'))
    p.on('console',m=>{if(m.text().includes(privateMarker))errors.push('private console')})
  })
  await c.route('**/*',async route=>{
    const r=route.request(),u=new URL(r.url())
    if(u.origin!==url||r.method()!=='GET'||(decodeURIComponent(r.url())+JSON.stringify(r.headers())).includes(privateMarker)){
      errors.push('unapproved request');return route.abort()
    }
    calls.push(u.pathname)
    if((revise||unavailable)&&u.pathname==='/api/overview'){
      const response=await route.fetch()
      const json=await response.json()
      const data=json.economies.find(e=>e.iso==='DEU').cards.find(x=>x.indicator_id==='cpi_inflation')
      data.points.find(p=>p.period==='2020-01-01').value=unavailable?null:.6
      return route.fulfill({response,json})
    }
    return route.continue()
  })
  return c
}
const summary=p=>p.locator('.storySheet a.resumeFinding')
const topics=p=>p.locator('.storySheet .topicTabs')
async function save(p,denied=false){
  await p.locator('.studySave').click()
  const dialog=p.locator('.jCompose')
  await dialog.locator('textarea[name=view]').fill(privateMarker)
  await dialog.locator('textarea[name=condition]').fill(privateMarker+'-condition')
  if(denied){
    await p.evaluate(k=>{
      const old=Storage.prototype.setItem
      window.restoreWrites=()=>{Storage.prototype.setItem=old}
      Storage.prototype.setItem=function(n,v){if(n===k)throw new DOMException('denied','SecurityError');return old.call(this,n,v)}
    },key)
    await dialog.locator('button[type=submit]').click()
    await dialog.locator('[role=alert]').waitFor()
    assert.equal(await stored(p),null)
    assert((await dialog.locator('[name=view]').inputValue())===privateMarker)
    await p.evaluate(()=>window.restoreWrites())
  }
  await dialog.locator('button[type=submit]').click()
  await dialog.waitFor({state:'hidden'})
}
const stored=p=>p.evaluate(k=>JSON.parse(localStorage.getItem(k)),key)
const complete=p=>summary(p).filter({hasText:'数据未变'}).waitFor()
const revised=p=>summary(p).filter({hasText:/2020 CPI 涨幅 修订.*→ 0.6%/}).waitFor()
const capture=async(p,label)=>{await p.evaluate(()=>document.fonts.ready);await p.screenshot({path:path.join(folder,'return-'+label+'-390.png'),mask:[p.locator('.savedFinding blockquote,.savedFinding blockquote+p')],maskColor:'#d1d8d6'})}
async function targetForShot(p){
  await p.locator('.savedFinding:focus .findingCheck').scrollIntoViewIfNeeded()
  await capture(p,'journal-'+port)
}
async function check(browser){
  if(selected('blocked')){
    const c=await context(browser),p=await c.newPage()
    await p.addInitScript(()=>{Storage.prototype.setItem=()=>{throw new DOMException('Quota','QuotaExceededError')}})
    calls=[]
    await p.goto(after+'/')
    await p.locator('.studySave').waitFor()
    assert(!calls.some(u=>/\/journal[-.]/i.test(u)))
    assert.equal(await summary(p).count(),0)
    await c.close()
    console.log('PASS blocked empty storage · no journal')
  }
  if(selected('english')){
    const c=await context(browser)
    const p=await c.newPage()
    await p.setViewportSize({width:320,height:680})
    await p.addInitScript(()=>{
      localStorage.setItem('macropulse.locale.v1','en')
      localStorage.setItem('macropulse.theme.v1','dark')
    })
    await p.goto(after+t1+'&topicMode=1')
    await save(p)
    await summary(p).filter({hasText:'Checked, unchanged'}).waitFor()
    const initial=await stored(p)
    revise=true
    await p.reload()
    await summary(p).filter({hasText:/2020 CPI inflation revised 0.14% → 0.6%/}).waitFor()
    assert.equal(await p.evaluate(()=>document.documentElement.dataset.theme),'dark')
    assert(await summary(p).evaluate(el=>el.scrollWidth<=el.clientWidth+1))
    await summary(p).evaluate(el=>el.scrollIntoView({block:'center'}))
    await p.screenshot({path:path.join(folder,'return-en-dark-'+port+'-320.png')})
    await summary(p).tap()
    const card=p.locator('.savedFinding')
    const click=async name=>card.getByRole('button',{name,exact:true}).click()
    await card.getByText('Review needed',{exact:true}).waitFor()
    await click('Revise')
    await card.locator('[name=view]').fill(privateMarker+'-v2')
    await click('Save new version')
    await card.getByText(/v2 · Revised/).waitFor()
    await click('Use new evidence as baseline')
    await card.getByText(/v3 · Rebased/).waitFor()
    await card.getByText(/No readings changed/).waitFor()
    await click('Withdraw')
    await card.getByText(/v4 · Withdrawn/).waitFor()
    await card.locator('.findingHistory summary').first().click()
    assert.equal(await card.locator('.findingHistory > section').count(),3)
    const [row]=await stored(p)
    assert.equal(row.versions.map(v=>v.action).join(),'initial,revise,rebase,withdraw')
    assert(JSON.stringify(row.versions[0])===JSON.stringify(initial[0].versions[0]))
    assert.equal(row.versions[2].evidence.data.rows[7].a,.6)
    assert(await card.evaluate(el=>el.scrollWidth<=el.clientWidth+1))
    await p.goto(after+t1)
    await p.locator('.studySave').waitFor()
    assert.equal(await summary(p).count(),0)
    revise=false
    await c.close()
    console.log('PASS 320 × 680 English dark · revise, rebase to 0.6, withdraw, 4 linked versions and original bytes unchanged, no further reminder')
  }
  if(!selected('single')&&!selected('two')&&!selected('daily'))return
  const c=await context(browser)
  const p=await c.newPage(),watch=await c.newPage()
  calls=[]
  await Promise.all([p.goto(after+t1),watch.goto(after+'/')])
  await Promise.all([p.locator('.studySave').waitFor(),topics(watch).waitFor(),watch.locator('.studySave').first().waitFor()])
  const title=await watch.locator('.storySheet h1').first().innerText()
  assert(!calls.some(u=>/\/(journal|PendingFindings|StudyDialog)[-.]/i.test(u)))
  assert.equal(await summary(p).count(),0)
  await p.bringToFront()
  await save(p,selected('single'))
  await Promise.all([complete(p),complete(watch)])
  const later=await c.newPage()
  await later.goto(after+'/')
  await Promise.all([complete(later),later.locator('.studySave').first().waitFor()])
  assert.equal(await later.locator('.storySheet h1').first().innerText(),title)
  assert.equal(await later.evaluate(()=>scrollY),0)
  await capture(later,'root-'+port)
  assert.equal((await stored(p)).length,1)
  for(const page of [p,watch,later]){
    assert.equal(await summary(page).count(),1)
    assert(!(await summary(page).evaluate(el=>el.outerHTML)).includes(privateMarker))
    assert.equal(await summary(page).getAttribute('href'),t1.slice(1))
  }
  if(selected('single')){
    await later.evaluate(()=>{Object.defineProperty(navigator,'onLine',{configurable:true,value:false});dispatchEvent(new Event('offline'))})
    await summary(later).filter({hasText:'离线'}).waitFor()
    await later.evaluate(()=>{delete navigator.onLine;dispatchEvent(new Event('online'))})
    await complete(later)
    unavailable=true
    await later.goto(after+'/?page=research&journal=1')
    const card=later.locator('.savedFinding')
    await card.getByText(/原样本有读数缺失/).waitFor()
    unavailable=false
    await card.getByRole('button',{name:'刷新复查'}).click()
    await card.getByText(/原窗内没有观测值变化/).waitFor()
    assert.equal((await stored(later))[0].versions.length,1)
    await p.bringToFront()
    await p.reload()
    await complete(p)
    await summary(p).evaluate(el=>el.scrollIntoView({block:'center',behavior:'instant'}))
    await capture(p,'single-'+port)
    assert.equal(await watch.locator('.storySheet h1').first().innerText(),title)
    await summary(watch).click()
    await watch.locator('.studySave').waitFor()
    assert.equal(watch.url(),after+t1)
    console.log('PASS non-loaded first visit, write permission restored, same-page write, open and new tabs, offline recovery, lost observation then manual recheck, public reopen')
  }
  if(!selected('two')&&!selected('daily')){await c.close();return}
  // The index trial is a second, distinct study of the same reading.
  await p.bringToFront()
  await p.goto(after+t1+'&topicMode=1')
  await save(p)
  const entries=await stored(p)
  assert.equal(entries.length,2)
  const chosen=entries[0].id
  revise=true
  await p.goto(after+'/')
  const all=summary(p).filter({hasText:/2020 CPI 涨幅 修订.*→ 0.6%/})
  await Promise.all([all.nth(1).waitFor(),p.locator('.studySave').first().waitFor()])
  assert.equal(await all.count(),2)
  assert.equal(await p.locator('.storySheet h1').first().innerText(),title)
  async function visit(link,id=chosen){
    await link.click()
    const target=p.locator('.savedFinding:focus')
    await target.waitFor()
    assert((await target.getAttribute('id'))==='finding-'+id)
    assert.equal(p.url(),after+'/?page=research&journal=1')
    assert((await target.locator('blockquote').innerText())===privateMarker)
    await target.locator('.findingCheck').filter({hasText:'2020 CPI 涨幅 修订'}).waitFor()
    return target
  }
  if(!selected('daily')||selected('two')){
  for(const i of [1,0]){
    const link=all.nth(i)
    const scroll=await link.evaluate(el=>{el.scrollIntoView({block:'center',behavior:'instant'});return scrollY})
    if(i)await capture(p,'revision-'+port)
    assert(!(await p.evaluate(()=>[...document.links].some(el=>el.href.includes('test-value-')))))
    await visit(link,entries[i].id)
    if(i)await targetForShot(p)
    await p.goBack()
    await p.locator('.resumeFinding:focus').waitFor()
    assert(await link.evaluate(el=>el===document.activeElement))
    assert.equal(p.url(),after+'/')
    const returned=await p.evaluate(()=>scrollY)
    assert(Math.abs(scroll-returned)<5,'home scroll '+scroll+' → '+returned)
    console.log('PASS unchanged public headline, pending item',i+1,'reopened and returned to focus, scroll',scroll,returned)
  }
  await p.goto(after+'/?page=overview&panel=desk&country=USA')
  const alerts=p.locator('.deskNav [data-tab=alerts]')
  await alerts.click()
  const links=p.locator('.deskBody .pendingFindings .findingReviewLink')
  await links.nth(1).waitFor()
  const box=p.locator('.deskBody .deskCheck input[type=checkbox]').first()
  await box.check()
  await links.first().scrollIntoViewIfNeeded()
  const body=p.locator('.desk .dialogContent')
  const old=await body.evaluate(el=>el.scrollTop)
  await visit(links.first())
  await p.goBack()
  await p.locator('.deskBody .findingReviewLink:focus').waitFor()
  assert(await box.isChecked())
  assert(Math.abs(await body.evaluate(el=>el.scrollTop)-old)<=4)
  console.log('PASS workspace opens same study, checkbox, scroll and focus restored')
  }
  await p.goto(after+'/?daily=1')
  const daily=p.locator('.daily .pendingFindings .findingReviewLink')
  await daily.nth(1).waitFor()
  const target=await visit(daily.first())
  await target.getByRole('button',{name:'暂缓',exact:true}).click()
  await p.locator('.savedFinding').filter({hasText:'已暂缓，仍可复查'}).getByText('已暂缓，仍可复查',{exact:true}).waitFor()
  await p.goBack()
  await daily.first().waitFor()
  assert.equal(await daily.count(),1)
  assert((await stored(p))[0].versions.length===2)
  assert((await stored(p))[1].versions.length===1)
  await p.goto(after+'/')
  await revised(p)
  await summary(p).click()
  assert((await p.locator('.savedFinding:focus').getAttribute('id'))==='finding-'+entries[1].id)
  console.log('PASS daily opens same study and defer only that event, second reminder remains on home')
  await c.close()
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  console.log(browser.version(),port)
  try{await check(browser);assert.deepEqual(errors,[])}
  finally{await browser.close()}
})().catch(e=>{console.error('FAIL',e.name,e.stack.split('\n').filter(l=>l.includes('check_clarity_records')).map(l=>l.split('cjs:').pop()).slice(0,3));process.exitCode=1})
