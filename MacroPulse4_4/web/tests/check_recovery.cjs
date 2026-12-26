// Simulations stay inside a new browser context. No writes to the Daily directory.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const base='http://127.0.0.1:'+Number(process.argv[2]??5174)+'/'
const old='2026-12-19-122714-40c8d6',later='2026-12-20-120000-abcdef'
const id='nyfed:2026-12-17'
const link=edition=>'?daily=1&edition='+edition+'&record='+encodeURIComponent(id)
const key='macropulse.personal.desk.v2'
const role=(root,name)=>root.getByRole('button',{name,exact:true})
async function run(browser){
  const ctx=await browser.newContext({viewport:{width:390,height:844},hasTouch:true})
  const errors=[]
  const raw=await (await ctx.request.get(base+'api/daily?edition='+old)).json()
  const revised=structuredClone(raw)
  revised.edition=revised.latest=later
  revised.cutoff='2026-12-20T12:00:00+08:00'
  revised.history.unshift({label:'Synthetic',file:later+'.html'})
  const row=revised.entries.find(r=>r.id===id)
  row.prior_version=row.version
  row.version='a'.repeat(64)
  row.fact='Synthetic revision B'
  let latest=raw,mode='live'
  await ctx.route('**/*',async route=>{
    const req=route.request(),url=new URL(req.url())
    if(req.method()!=='GET'||!req.url().startsWith(base)||['/api/briefing','/api/research','/api/labor'].includes(url.pathname)){
      errors.push(req.method()+' '+url.pathname)
      return route.abort()
    }
    if(url.pathname==='/api/overview'){
      if(mode==='offline')return route.fulfill({status:503,json:{error:'Simulated offline'}})
      if(mode==='cache'){
        const res=await route.fetch()
        return route.fulfill({json:{...await res.json(),cached:true,warning:'Simulated cache'}})
      }
    }
    if(url.pathname==='/api/daily'){
      const edition=url.searchParams.get('edition')
      return route.fulfill({json:!edition?latest:edition===old?{...raw,latest:latest.edition}:revised})
    }
    return route.continue()
  })
  const page=await ctx.newPage()
  page.on('pageerror',e=>errors.push(e.message))
  page.setDefaultTimeout(8500)
  const at=s=>page.locator(s)
  const show=s=>at(s).first().waitFor()
  const desk=async()=>{await at('header button.mobile').tap();await role(at('dialog.nav'),'我的工作台').tap();await show('.deskBody')}
  const close=async()=>{await page.keyboard.press('Escape');await at('dialog').waitFor({state:'hidden'})}
  const open=async q=>{await page.goto(base+q);await show('.app')}
  const read=()=>page.evaluate(k=>JSON.parse(localStorage.getItem(k)),key)
  await open('?page=overview')
  await page.evaluate(()=>localStorage.setItem('macropulse.watchlist.v1','["CHN"]'))
  await open('?daily=1')
  await show('.bulletin, .dailyQuiet')
  await at('header .search').tap()
  await at('.library input').fill(id.slice(6))
  await at('.libraryRow').filter({hasText:'高价端'}).first().tap()
  await at('.record .save').tap()
  await at('.record .save[aria-pressed=true]').waitFor()
  assert.equal((await read()).pins[0].edition,old)
  assert.deepEqual((await read()).countries,['CHN'])
  await close()
  latest=revised
  await open(link(later))
  await show('.app .record')
  assert.match(await at('.record').innerText(),/Synthetic revision B/)
  await at('.record .save').tap()
  await at('.record .save[aria-pressed=true]').waitFor()
  assert.equal((await read()).pins.length,2)
  await close()
  await at('.dailyTabs').getByRole('button',{name:/跟踪/}).tap()
  await show('.tracking .tracked')
  assert.equal(await at('.tracked').count(),1)
  assert.equal(await at('.dailyTabs button').filter({hasText:'跟踪'}).locator('span').innerText(),'1')
  await at('.tracking .tracked button:last-child').tap()
  await at('.tracking .tracked').waitFor({state:'hidden'})
  assert.deepEqual((await read()).pins.map(p=>p.edition),[old])
  await at('header .search').tap()
  await at('.library input').fill(id.slice(6))
  await at('.libraryRow').filter({hasText:'高价端'}).first().tap()
  await at('.record .save').tap()
  await at('.record .save[aria-pressed=true]').waitFor()
  await close()
  await at('.dailyTabs').getByRole('button',{name:/跟踪/}).tap()
  await role(page,'在工作台查看全部跟踪 (2)').tap()
  await show('.deskRow')
  assert.equal(await at('.deskRow').count(),2)
  const original=at('.deskRow').filter({hasText:'2026-12-19'})
  await role(original,'开启复查').tap()
  await role(original,'复查已开启').waitFor()
  await at('.deskNav button').nth(3).tap()
  await show('.deskRow')
  for(let attempt=0;attempt<3;attempt++){
    await role(page,'检查更新').tap()
    await role(page,'检查更新').waitFor()
    assert.equal(await at('.deskRow').count(),1)
  }
  assert.match(await at('.deskRow').innerText(),/Synthetic revision B/)
  await role(page,'关闭此提醒').tap()
  assert.equal((await read()).pins.length,2)
  await at('.deskNav button').first().tap()
  await original.locator('a.deskPrimary').tap()
  await show('.record')
  assert.doesNotMatch(await at('.record').innerText(),/Synthetic revision B/)
  assert.equal(new URL(page.url()).searchParams.get('edition'),old)
  await close()
  await desk()
  await at('.deskNav button').last().tap()
  const saved=await read()
  const backup=Buffer.from(JSON.stringify({format:'macropulse-personal-workspace',version:1,...saved}))
  await close()
  await page.evaluate(()=>localStorage.clear())
  await open('?page=overview')
  await desk()
  await at('.deskNav button').last().tap()
  const file=at('.deskSection .deskActions input[type=file]')
  await file.setInputFiles({name:'bad.json',mimeType:'application/json',buffer:Buffer.from('{')})
  await page.getByText(/无法读取备份/).waitFor()
  assert.equal(await read(),null)
  await file.setInputFiles({name:'sample.json',mimeType:'application/json',buffer:backup})
  await show('.deskCounters')
  assert.equal(await read(),null)
  await role(page,'确认恢复').tap()
  await page.getByText('备份已恢复。',{exact:true}).waitFor()
  assert.equal((await read()).pins.length,2)
  await close()
  await page.addInitScript(()=>{Storage.prototype.setItem=function(){throw new DOMException('quota','QuotaExceededError')}})
  await open(link(old))
  await show('.app .record')
  await at('.record .save').tap()
  await at('.record [role=status]').filter({hasText:'当前页面'}).waitFor()
  assert.equal((await read()).pins.length,2)
  mode='cache'
  await open('?page=research'+link(old).slice(8))
  await show('.evidenceStudy')
  assert.match(await at('.notice').first().innerText(),/Simulated cache/)
  mode='offline'
  await page.goto(base+'?daily=1&record=missing')
  await show('.dailyEmpty [role=alert]')
  assert.equal(await page.getByText('返回概览',{exact:true}).count(),1)
  assert.equal(await page.getByRole('link',{name:'返回概览'}).getAttribute('href'),'?page=overview')
  await role(page,'查看最新一期').tap()
  await show('.dailyTabs')
  assert.equal(await at('.issuePicker select').inputValue(),later)
  await page.goto(base+link(old))
  await show('.record')
  await at('.record .researchDaily').tap()
  await show('.evidenceStudy')
  assert.equal(await at('.evidenceStudy a.secondary').count(),0)
  await page.goto(base+'?page=research&review=1')
  await show('.reviewLab')
  await role(page,'我的工作台').tap()
  await show('.deskBody')
  assert.deepEqual(errors,[])
  console.log('Synthetic two editions, revision dedup ×3, touch, legacy pins, restore, quota, cached and offline pathways OK')
  await ctx.close()
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{await run(browser)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
