// 4.5. Synthetic issues are intercepted in isolated contexts on one loopback origin.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>1024&&port<=65535)
const origin='http://127.0.0.1:'+port
const key='macropulse.daily.read.v1'
const ids=['2026-01-02-080000-abcdef','2026-01-03-080000-123abc','2026-01-04-080000-aaa111']
const [first,second,third]=ids
const day=id=>id.slice(0,10)
const source='ecb'
const previous=[['存款便利利率','2%']]
const a={id:'a',source,org:'ECB',region:'欧元区',topic:'政策利率',metric:'policy',day:day(first),
  period:day(first),published:day(first),first:day(first),title:'基期读数',fact:'基期利率 2%',
  why:'核对融资成本',caveat:'传导可能滞后',next:'核对下一次发布',version:'v1',badge:'基线',stale:false,
  urls:[],trend:[],values:{rate:2},metrics:previous}
const v2={...a,version:'v2',prior_version:'v1',published:day(second),badge:'修订',title:'修订读数',
  values:{rate:2.5},metrics:[['存款便利利率','2.5%']],fact:'存款便利利率修订为 2.5%'}
const b={...a,id:'b',first:day(third),day:day(third),period:day(third),published:day(third),
  badge:'新增',title:'新增读数',fact:'存款便利利率为 3%',values:{rate:3},metrics:[['存款便利利率','3%']]}
const revised=[source,'a','v2',true,v2.fact],added=[source,'b','v1',false,b.fact]
function issue(edition,latest,mode){
  const editions=mode==='sameDay'?['2026-01-04-050000-222abc','2026-01-04-060000-123abc',third]:ids
  const index=editions.indexOf(edition)
  assert.ok(index>=0&&index<=editions.indexOf(latest))
  const stamp=day(edition)+' 08:00'
  const quiet=['quiet','source','gap','unchanged'].includes(mode)
  const entries=[[a],[v2],[{...v2,badge:'留档',stale:mode==='source'},...quiet?[]:[b]]][index]
  const readings=editions.slice(0,index+1).reverse().map(id=>({
    edition:id,incomplete:false,changes:id===editions[0]?[]:id===editions[1]?[revised]:quiet?[]:[added],
  }))
  if(mode==='expired')for(let i=1;i<=28;i++)readings.push({edition:'2025-12-'+String(31-i).padStart(2,'0')+'-080000-abcdef',incomplete:false,changes:[]})
  if(mode==='partial'||mode==='gap')Object.assign(readings[1],{incomplete:true,changes:[]})
  if(mode==='duplicate'&&index===2)readings[0].changes.push([source,'a','v2',false,'Reprint'])
  if(mode==='source')readings[0].incomplete=true
  const history=editions.slice(0,editions.indexOf(latest)+1).reverse().map(id=>({file:id+'.html',label:day(id)}))
  return {edition,latest,history,readings,before:index===1?{a:previous}:{},rule_version:1,
    stamp,made:stamp,cutoff:day(edition)+'T08:00:00+08:00',baseline:index===0,failed:mode==='failed',
    entries,major:quiet?[]:[index===2?'b':'a'],signals:[],new_count:Number(!quiet&&index===2),
    revised_count:Number(index===1),links:[],tracking:[],timelines:[],policy:null,audit:null,
    sources:[{key:source,name:'ECB',status:mode==='source'?'失败':'正常',count:mode==='source'?0:entries.length,detail:''}],
    lead:index===0?a.fact:quiet?'沿用归档':'核对最新政策利率',status:'合成样本'}
}
async function session(browser,{anchor=null,mobile=false,mode='',latest=third}={}){
  const errors=[]
  const setting={mode,latest}
  const context=await browser.newContext({reducedMotion:'reduce',serviceWorkers:'block',locale:'zh-CN',
    storageState:{cookies:[],origins:anchor?[{origin,localStorage:[{name:key,value:anchor}]}]:[]},
    viewport:{width:mobile?390:1440,height:mobile?844:900},hasTouch:mobile,isMobile:mobile})
  context.on('page',p=>{p.setDefaultTimeout(8000);p.on('pageerror',e=>errors.push(e.message))})
  await context.route('**/*',route=>{
    const req=route.request(),url=new URL(req.url())
    if(url.origin!==origin||req.method()!=='GET'){
      errors.push([url.pathname,req.method()])
      return route.abort()
    }
    if(url.pathname!=='/api/daily'||setting.mode==='local')return route.continue()
    if(setting.mode==='offline')return route.abort('internetdisconnected')
    const requested=url.searchParams.get('edition')||setting.latest
    return route.fulfill({json:issue(requested,setting.latest,setting.mode)})
  })
  const open=async(query='',init)=>{
    const page=await context.newPage()
    if(init)await page.addInitScript(init)
    await page.goto(origin+'/?daily=1'+query)
    await page.locator(setting.mode==='offline'?'.dailyEmpty button':'.daily .editionOutcomes').first().waitFor()
    return page
  }
  return {setting,open,close:async()=>{await context.close();assert.deepEqual(errors,[])}}
}
const settle=page=>page.evaluate(async()=>{
  for(let i=0;i<6;i++)await new Promise(r=>requestAnimationFrame(r))
})
const read=page=>page.evaluate(k=>localStorage.getItem(k),key)
const marked=(page,id)=>page.waitForFunction(([k,v])=>localStorage.getItem(k)===v,[key,id])
const text=(page,selector)=>page.locator(selector).innerText()
const since=page=>text(page,'.daily [data-since]')
async function publicData(page){
  const annual=page.locator('.dailyPublicChanges[data-state=latest]')
  await annual.waitFor()
  assert.equal(await annual.locator('.executive').count(),0)
  const heading=await text(page,'.daily .bulletin h2,.dailyQuiet h2')
  const date=await text(page,'.daily .bulletin .period,.dailyQuietDate')
  // The disabled zero-source-gap button is hidden below 600px.
  const outcomes=await page.locator('.editionOutcomes [data-outcome]').allTextContents()
  const status=await annual.locator('[role=status]').innerText()
  const rows=await annual.locator('.dailyPublicReading').allInnerTexts()
  assert.ok(rows.length>0)
  assert.match(status,/缺少可比历史批次/)
  return {heading,date,outcomes,status,rows}
}
const checks={
  async local(browser){
    const s=await session(browser,{mode:'local'})
    const p=await s.open()
    const {rows,...summary}=await publicData(p)
    const edition=await p.locator('.issuePicker select').inputValue()
    assert.ok((await p.locator('.daily .bulletin,.dailyQuiet').first().evaluate(el=>el.compareDocumentPosition(document.querySelector('.dailyPublicChanges'))))&4)
    const result={edition,...summary,annual:'latest',executive:0,backgrounds:rows.length}
    await s.close()
    return result
  },
  async reading(browser){
    const A=await session(browser,{latest:first,mobile:true})
    const B=await session(browser)
    const initial=await A.open()
    await marked(initial,first)
    await initial.close()
    A.setting.latest=third
    const returning=await A.open(),fresh=await B.open()
    const {rows,...summary}=await publicData(returning)
    assert.deepEqual(await publicData(fresh),{rows,...summary})
    assert.equal(summary.heading,b.fact)
    assert.equal(await text(returning,'[data-outcome=new] b'),'1')
    assert.equal(await text(returning,'[data-outcome=repeated] b'),'1')
    assert.equal(await text(returning,'[data-outcome=revised] b'),'0')
    await marked(returning,third)
    await marked(fresh,third)
    const local=await since(returning)
    assert.match(local,/2026-01-02.*新增 1 · 修订 1/)
    assert.doesNotMatch(local,/缺口/)
    assert.equal(await fresh.locator('[data-since]').count(),0)
    const noRead=await text(fresh,'[data-baseline]')
    assert.match(noRead,/尚无已读基线/)
    assert.equal(new URL(returning.url()).search,'?daily=1')
    await returning.locator('[data-since] summary').tap()
    const links=returning.locator('[data-since] a')
    assert.equal(await links.count(),2)
    assert.ok(await returning.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    const targets=[]
    for(const [i,id,row] of [[1,second,v2],[0,third,b]]){
      const link=links.nth(i)
      assert.ok((await link.innerText()).includes(row.fact))
      const popup=returning.waitForEvent('popup')
      await link.tap()
      const article=await popup
      await article.locator('.record').waitFor()
      const query=new URL(article.url()).searchParams
      assert.deepEqual(Object.fromEntries(query),{daily:'1',edition:id,record:row.id})
      const record=await text(article,'.record')
      assert.ok(record.includes(row.fact)&&record.includes(id))
      if(id===second){
        assert.match(record,/2% → 2.5%/)
        assert.equal(await article.locator('.dailyPublicChanges,[data-since]').count(),0)
      }
      targets.push([id,row.id,row.fact])
      await article.close()
      assert.equal(await read(returning),third)
      assert.equal(await returning.locator('[data-since] details[open]').count(),1)
    }
    await A.close()
    await B.close()
    return {...summary,equalPublic:true,A:local,B:noRead,marked:third,targets}
  },
  async guards(browser){
    const s=await session(browser,{anchor:first,mode:'offline'})
    const guard=async page=>{
      await settle(page)
      assert.equal(await read(page),first,s.setting.mode)
      await page.close()
    }
    const offline=await s.open()
    assert.match(await text(offline,'.dailyEmpty'),/暂时无法读取/)
    await guard(offline)
    s.setting.mode='failed'
    const failed=await s.open()
    assert.match(await text(failed,'.daily'),/更新未完成/)
    await guard(failed)
    s.setting.mode=''
    const historical=await s.open('&edition='+second)
    const revision=await text(historical,'.bulletin')
    assert.match(revision,/2% → 2.5%/)
    assert.equal(await historical.locator('.dailyPublicChanges,[data-since]').count(),0)
    await historical.evaluate(()=>fetch('/api/daily?edition=').then(r=>r.json()).then(d=>d.edition))
    await guard(historical)
    const invalid=await s.open('&edition='+third+'&record=missing')
    await invalid.locator('.daily [role=alert]').first().waitFor()
    await guard(invalid)
    const hidden=await s.open('',()=>Object.defineProperty(document,'visibilityState',{configurable:true,value:'hidden'}))
    await settle(hidden)
    assert.equal(await read(hidden),first)
    await hidden.evaluate(()=>{delete document.visibilityState;document.dispatchEvent(new Event('visibilitychange'))})
    await marked(hidden,third)
    await s.close()
    return {unchanged:first,scenarios:['offline request','failed refresh','read archive','prefetch','invalid record','simulated hidden tab'],visible:third,revision}
  },
  async disabled(browser){
    const s=await session(browser)
    const p=await s.open('',()=>{
      Object.defineProperty(window,'localStorage',{get(){throw new DOMException('Denied','SecurityError')}})
    })
    const {heading,status}=await publicData(p)
    assert.equal(heading,b.fact)
    assert.equal(await p.locator('[data-since]').count(),0)
    await s.close()
    return {heading,status}
  },
  async sameDay(browser){
    const s=await session(browser,{anchor:'2026-01-04-050000-222abc',mode:'sameDay'})
    // Reuse two neighboring releases inside this day's retained history.
    const p=await s.open()
    await marked(p,third)
    const detail=await since(p)
    assert.match(detail,/同日不同刊次。.*新增 1 · 修订 1/)
    await p.locator('[data-since] summary').click()
    const popup=p.waitForEvent('popup')
    await p.locator('[data-since] a').last().click()
    const source=await popup
    await source.locator('.record').waitFor()
    const actual=new URL(source.url()).searchParams.get('edition')
    assert.equal(actual,'2026-01-04-060000-123abc')
    assert.match(await source.locator('.record').innerText(),/2% → 2.5%/)
    await s.close()
    return {detail,actual}
  },
  async expired(browser){
    const s=await session(browser,{anchor:'2025-01-01-000000-222abc',mode:'expired'})
    const p=await s.open()
    await marked(p,third)
    const detail=await since(p)
    assert.match(detail,/31 刊.*无法确认变化/)
    assert.doesNotMatch(detail,/新增 0 · 修订 0/)
    await s.close()
    return {detail}
  },
  async damaged(browser){
    const s=await session(browser,{anchor:'invalid-local-anchor'})
    const p=await s.open()
    await marked(p,third)
    assert.equal(await p.locator('[data-since]').count(),0)
    const notice=await text(p,'[data-baseline]')
    assert.match(notice,/损坏/)
    await s.close()
    return {reset:third,notice}
  },
}
for(const mode of ['partial','duplicate','quiet','source','gap','unchanged']){
  checks[mode]=async browser=>{
    const s=await session(browser,{anchor:mode==='unchanged'?second:first,mode})
    const p=await s.open('',mode==='duplicate'?()=>localStorage.setItem('macropulse.locale.v1','en'):undefined)
    await settle(p)
    const state=await p.locator('.dailyQuiet').first().count()?await p.locator('.dailyQuiet').getAttribute('data-state'):null
    if(mode==='source'){
      assert.equal(state,'unverified')
      assert.equal(await text(p,'[data-outcome=new] b'),'—')
      assert.equal(await read(p),first)
      assert.equal(await p.locator('[data-since]').count(),0)
    }else{
      await marked(p,third)
      const changes=await since(p)
      if(mode==='partial'){
        assert.match(changes,/缺口.*新增 1 · 修订 0/)
        assert.equal(await p.locator('[data-since] a').count(),1)
      }
      if(mode==='gap'||mode==='unchanged'){
        assert.equal(await p.locator('[data-since] a').count(),0)
        assert.match(changes,mode==='gap'?/无法确认变化/:/新增 0 · 修订 0/)
      }
      if(mode==='duplicate'){
        assert.match(changes,/New 1 · Revised 1/)
        await p.locator('[data-since] summary').press('Enter')
        const rows=p.locator('[data-since] a')
        assert.equal(await rows.count(),2)
        const earlier=rows.filter({hasText:'Revised'})
        assert.match(await earlier.innerText(),/2\.5%/)
        assert.ok((await earlier.getAttribute('href')).includes(second))
      }
      if(mode==='quiet'){
        assert.equal(state,'quiet')
        assert.match(changes,/新增 0 · 修订 1/)
      }
    }
    const result={state,heading:await text(p,'.daily .bulletin h2,.dailyQuiet h2'),anchor:await read(p),
      since:await p.locator('[data-since]').allInnerTexts()}
    await s.close()
    return result
  }
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{
    for(const scenario of process.argv.length>3?process.argv.slice(3):Object.keys(checks)){
      try{console.log(JSON.stringify({scenario,...await checks[scenario](browser)}))}
      catch(error){console.error(scenario,error);process.exitCode=1}
    }
  }finally{await browser.close()}
})()
