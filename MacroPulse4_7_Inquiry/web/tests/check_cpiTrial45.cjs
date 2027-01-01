// Disposable profiles only. Never read live journals or navigate off the candidate origin.
const assert=require('node:assert/strict')
const fs=require('node:fs/promises')
const {chromium}=require('playwright-core')
const {parseCsv}=require('../src/research/localCsv.ts')
const port=+process.argv[2],out=process.argv[3]
const run=process.env.CPI_RUN??''
assert(Number.isInteger(port)&&port>1024&&port<65536&&port!==5458)
const base='http://127.0.0.1:'+port
const start=base+'/?page=comparison&country=CHN&peer=JPN&metric=cpi_inflation&cmp_from=2016&cmp_through=2025&mp_v=1&mp_time=calendar&mp_goal=mean'
const journal=base+'/?page=research&journal=1'
const original='macropulse.personal.findings.v1',contrast='macropulse.personal.contrasts.v1'
const privateText='TEST-LOCAL-ONLY-'+Math.random().toString(36).slice(2)
const read=(p,k)=>p.evaluate(k=>localStorage.getItem(k),k)
const button=(p,name)=>p.getByRole('button',{name,exact:true}).first()
const errors=[]
async function page(b,width=390,en=false){
  const context=await b.newContext({viewport:{width,height:width>760?900:width===320?680:844},serviceWorkers:'block',acceptDownloads:true,
    colorScheme:en?'dark':'light',locale:en?'en-US':'zh-CN',isMobile:width<760,hasTouch:width<760,reducedMotion:'reduce'})
  const p=await context.newPage()
  p.setDefaultTimeout(7500)
  p.on('pageerror',e=>errors.push(e.message))
  await p.addInitScript(en=>{
    if(en)localStorage.setItem('macropulse.locale.v1','en')
    Object.defineProperty(navigator,'clipboard',{value:{writeText:s=>{window.copied=s}}})
    window.print=()=>{}
  },en)
  await p.context().route('**/*',async r=>{
    const req=r.request(),url=new URL(req.url())
    if(url.protocol==='blob:')return r.continue()
    if(url.origin!==base||req.method()!=='GET'||decodeURIComponent(url.href).includes(privateText)){
      errors.push('unsafe request '+url.pathname);return r.abort()
    }
    return r.continue()
  })
  return p
}
async function download(p,name){
  const pending=p.waitForEvent('download')
  await button(p,name).click()
  return fs.readFile(await (await pending).path(),'utf8')
}
async function csv(p,name,lab=false,n=9){
  const data=await download(p,name)
  const {head,body}=parseCsv(data)
  assert(!data.includes(privateText))
  const rows=body.map(r=>Object.fromEntries(head.map((k,i)=>[k,r[i]])))
  assert.equal(rows.length,lab?10:20)
  for(const r of rows){
    assert.equal(+r.matched_n,n)
    assert.equal(r.requested,'2016–2025')
    assert.equal(Math.sign(+r.mean_gap_pp),n===9?-1:1)
    if(n===9){
      assert.equal(r.omitted_year,'2016')
      assert.equal(r.matched_years,'2017|2018|2019|2020|2021|2022|2023|2024|2025')
      const omit=(r.period??r.year).startsWith('2016')
      assert.equal(r.sample_status,omit?'omitted_by_user':'included')
      assert((lab?r.CHN:r.raw)!=='')
    }
  }
  console.log(name,rows.length,'raw rows, n='+n,rows[0].first_mean,rows[0].second_mean,rows[0].mean_gap_pp)
}
async function trial(p,year='2016'){
  await p.locator('.trialPair').waitFor()
  assert.equal(await p.locator('.yearTrial select').inputValue(),year)
  const q=new URL(p.url()).searchParams
  assert.equal(q.get('mp_v'),'2');assert.equal(q.get('mp_omit'),year)
  assert.equal(q.get('mp_sample').split(',').length,10)
  const text=await p.locator('.trialPair').innerText()
  assert.match(text,/n = 10[\s\S]*1\.45%[\s\S]*1\.32%[\s\S]*n = 9/)
  if(year==='2016')assert.match(text,/1\.38%[\s\S]*1\.48%/)
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
}
async function stageA(b){
  const p=await page(b)
  await p.goto(start)
  const el=s=>p.locator(s).first()
  const dialog=el('dialog.judgment')
  async function capture(state){
    await p.evaluate(()=>scrollTo(0,0))
    await p.screenshot({path:out+'/cpi-390-'+state+'.png'})
  }
  await el('.tryYear').waitFor()
  await capture('original')
  await el('.saveFinding').click()
  await dialog.locator('[name=view]').fill(privateText)
  await button(dialog,'确认保存').click()
  await dialog.waitFor({state:'hidden'})
  const before=await read(p,original)
  assert.equal(JSON.parse(before)[0].versions[0].evidence.data.total.n,10)
  await button(p,'试试去掉 2016 年').tap()
  await trial(p)
  await capture('trial')
  console.log(await el('.trialPair').innerText())
  await el('.finding41').screenshot({path:out+'/cpi-390.png'})
  assert.equal(await p.locator('.cmp-grid tr[data-omit]').count(),1)
  assert.equal(await p.locator('.cmp-chart [data-omit]').count(),2)
  await el('.yearTrial select').selectOption('2021')
  await trial(p,'2021')
  for(const d of await p.locator('.cmp-chart [data-series] > path').evaluateAll(nodes=>nodes.map(n=>n.getAttribute('d')))){
    assert.equal(d.split('M').length,3)
  }
  await el('.yearTrial select').selectOption('2025')
  await trial(p,'2025')
  assert.match(await el('.cursorGap').innerText(),/剔除/)
  await button(p,'恢复原样本').tap()
  await el('.tryYear').waitFor()
  await capture('restore')
  assert.equal(new URL(p.url()).searchParams.get('mp_v'),'1')
  assert.equal(await read(p,contrast),null)
  assert.equal(await read(p,original),before)
  await el('.tryYear').tap()
  await el('.saveFinding').click()
  await button(dialog,'取消').click()
  assert.equal(await read(p,contrast),null)
  await el('.saveFinding').click()
  await dialog.locator('[name=view]').fill(privateText+'-trial')
  assert.equal(await dialog.locator('[name=rolling]').count(),0)
  await p.evaluate(key=>{
    const setter=Storage.prototype.setItem
    Storage.prototype.setItem=function(k,v){
      if(key===k){Storage.prototype.setItem=setter;throw Error('quota')}
      return setter.call(this,k,v)
    }
  },contrast)
  await button(dialog,'另存为新研究').click()
  await dialog.locator('[role=alert]').waitFor()
  assert.equal(await read(p,contrast),null)
  assert.equal(await read(p,original),before)
  await button(dialog,'另存为新研究').click()
  await dialog.waitFor({state:'hidden'})
  assert.equal(await read(p,original),before)
  const after=await read(p,contrast)
  assert.notEqual(JSON.parse(before)[0].id,JSON.parse(after)[0].id)
  console.log('PASS first/middle/last, chart break, restore, cancel, quota and retry, separate IDs and original bytes')
  await el('.catalogBar .copy').click()
  assert.match(await p.evaluate(()=>window.copied),/mp_omit=2016/)
  await csv(p,'当前图 CSV')
  await csv(p,'序列 CSV')
  const html=await download(p,'HTML')
  assert(!html.includes(privateText))
  assert.match(html,/仅剔除 2016 · n = 9/)
  assert.equal(html.split('对照剔除').length,3)
  await button(p,'打印 / 存为 PDF').click()
  assert.equal(await el('iframe[srcdoc]').getAttribute('srcdoc'),html)
  console.log('PASS clipboard, HTML and print share verified trial data')
  await el('a[href*="plan=economies"]').click()
  await trial(p)
  await csv(p,'对照 · 逐年复算 CSV',true)
  await el('.economyAnswer > details > summary').click()
  assert.match(await el('.labTable').innerText(),/2016 × 对照剔除/)
  await el('.yearTrial select').selectOption('2020')
  await trial(p,'2020')
  await button(p,'恢复原样本').click()
  await el('.tryYear').waitFor()
  assert.equal(await read(p,original),before)
  assert.equal(await read(p,contrast),after)
  console.log('PASS lab switch and restore do not write')
  await p.goto(journal)
  await el('.localTransfer > summary').click()
  await el('.localTransfer [type=checkbox]').check()
  const file=await download(p,'导出迁移文件')
  const {parts}=JSON.parse(file)
  assert.deepEqual(parts.findings,JSON.parse(before));assert.deepEqual(parts.contrasts,JSON.parse(after))
  const dest=await page(b,1440,true)
  const target=dest.locator('.localTransfer')
  await dest.goto(journal)
  await target.locator('summary').click()
  await target.locator('[type=file]').setInputFiles({name:'synthetic.json',mimeType:'application/json',buffer:Buffer.from(file)})
  await button(dest,'Restore new records only').click()
  await target.getByText(/Read back and verified/).waitFor()
  assert.equal(await read(dest,original),before)
  assert.equal(await read(dest,contrast),after)
  for(const n of [9,10]){
    const study=dest.locator('.savedFinding').filter({hasText:'n = '+n}).first()
    await study.locator('.findingCheck').getByText(/Same years revised/).waitFor()
    assert.doesNotMatch(await study.locator('.findingCheck').innerText(),/Backfilled|Review needed/)
    await study.locator('a[href*="page=comparison"]').first().click()
    if(n===9){
      await trial(dest)
      await dest.locator('.finding41').screenshot({path:out+'/cpi-1440.png'})
    }
    await csv(dest,'Chart CSV',false,n)
    await dest.goto(journal)
  }
  console.log('PASS two isolated profiles, exact restore, separate review and reopen, dark English desktop')
}
async function stageB(b){
  const p=await page(b,320,true)
  await p.goto(start)
  await p.locator('.tryYear').press('Enter')
  await trial(p)
  const href=p.url()
  const pick=p.locator('.cmp-result > .researchChoices .goalPicker select').first()
  await pick.selectOption('trend')
  assert.match(await p.locator('#cmp-finding').innerText(),/2016–2021.*China.*2022–2025.*Japan/)
  assert.equal(new URL(p.url()).searchParams.has('mp_omit'),false)
  await pick.selectOption('last')
  assert.match(await p.locator('#cmp-finding').innerText(),/Japan higher/)
  const stale=new URL(href)
  stale.searchParams.set('mp_sample',stale.searchParams.get('mp_sample').replace('2020,',''))
  await p.goto(stale.href)
  await p.locator('.cmp-result[data-valid=false] [role=alert]').waitFor()
  assert.equal(await p.locator('.saveFinding,.instrument button,#cmp-finding').count(),0)
  assert.equal(await p.locator('.cmp-grid tbody tr').count(),10)
  assert(await button(p,'Series CSV').isDisabled())
  console.log('PASS keyboard 320px, trend and last clear preview, unverifiable members pause conclusions')
}
async function confirmPlan(p,w){
  const plan=p.locator('dialog.search .cmdPlan').first()
  await plan.waitFor()
  assert.match(await plan.innerText(),w===1440?/Equal weights/:/年份等权计算/)
  assert(await plan.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&el.closest('dialog').scrollWidth<=el.closest('dialog').clientWidth+1))
  const a=plan.locator('a.runPlan')
  console.log('Confirmation',w,await a.boundingBox())
  await p.screenshot({path:out+'/cpi-'+run+w+'-plan.png'})
}
async function stageC(b){
  const p=await page(b,320)
  await p.goto(base+'/?page=research&country=CHN')
  const text=p.locator('.studyHome input').first()
  await text.fill('中国和日本过去十年通胀率的平均值谁高？')
  await text.press('Enter')
  await p.locator('.economyOffer a[href*="page=comparison"]').first().tap()
  await p.locator('.tryYear').waitFor()
  console.log('320×680 research entry → annual comparison. Original trigger at',await p.locator('.tryYear').boundingBox())
  await p.locator('.tryYear').tap()
  await trial(p)
  await p.locator('.yearTrial select:focus').waitFor()
  const frame=await p.locator('.trialPair').boundingBox()
  console.log('Comparison panel after activation',frame)
  assert(frame.y>0&&frame.y+frame.height<630)
  assert.match(await p.locator('.chartDesk').innerText(),/原样本笔记 · 含剔除年/)
  await p.screenshot({path:out+'/cpi-'+run+'320.png'})
  console.log('Trial, before scrolling, restore at',await button(p,'恢复原样本').boundingBox())
  await button(p,'看怎么算的').tap()
  const detail=p.locator('.gapDetail')
  assert.match(await detail.innerText(),/2016 已剔除/)
  assert.match(await detail.innerText(),/World Bank FP.CPI.TOTL.ZG/)
  assert.match(await detail.innerText(),/批次 c30d501ea409/)
  assert.equal(await detail.locator('tbody tr').count(),10)
  console.log('Tap after scrolling to calculation, y=',await p.evaluate(()=>window.scrollY))
  await detail.screenshot({path:out+'/cpi-'+run+'proof.png'})
  await button(p,'收起并返回').tap()
  await button(p,'按原样本追问').tap()
  const plan=p.locator('dialog.search .cmdPlan')
  await plan.waitFor()
  await confirmPlan(p,320)
  assert.equal(await plan.locator('.goalPicker select').inputValue(),'mean')
  const follow=new URLSearchParams(await plan.locator('a.runPlan').getAttribute('href'))
  assert.equal(follow.get('mp_v'),'1')
  assert.equal(follow.get('mp_omit'),null)
  assert.equal(follow.get('cmp_from'),'2016')
  await p.keyboard.press('Escape')
  await button(p,'恢复原样本').tap()
  await p.locator('.tryYear').waitFor()
  console.log('PASS touch, one-step raw evidence, follow-up original scope, one-step restoration')
}
async function home(b,w){
  const en=w===1440,p=await page(b,w,en)
  await p.goto(base)
  const activate=loc=>en?loc.press('Enter'):loc.tap()
  if(!en)await activate(p.getByRole('button',{name:/你想了解哪个经济现象/}).first())
  const cpi=p.getByRole('button',{name:en?/Try omitting a year/:/中日十年通胀均值/}).first()
  await cpi.waitFor()
  console.log(w,'Homepage offer',await cpi.boundingBox())
  await activate(cpi)
  await confirmPlan(p,w)
  await activate(p.locator('dialog.search .cmdPlan a.runPlan').first())
  const trigger=p.locator('.tryYear')
  await trigger.waitFor()
  assert.match(await trigger.innerText(),en?/Try excluding 2016/:/试试去掉 2016 年/)
  const shoot=async state=>{
    await p.evaluate(()=>scrollTo(0,0))
    await p.screenshot({path:out+'/cpi-'+run+w+'-'+state+'.png'})
  }
  await shoot('original')
  console.log(w,'one step to trial',await trigger.boundingBox())
  await activate(trigger)
  await trial(p)
  const restore=button(p,en?'Restore full sample':'恢复原样本')
  await p.locator('.yearTrial select:focus').waitFor()
  assert.match(await p.locator('.yearTrial').innerText(),en?/Order reversed/:/排序反转/)
  await p.screenshot({path:out+'/cpi-'+run+w+'-trial.png'})
  console.log(w,'one step to restore',await restore.boundingBox())
  await activate(restore)
  await trigger.waitFor()
  await shoot('restore')
  assert.equal(await read(p,original),null);assert.equal(await read(p,contrast),null)
  assert.match(await p.locator('#cmp-finding').innerText(),en?/China higher/:/中国更高/)
  const pick=p.locator('.cmp-result > .researchChoices select')
  for(const [goal,re] of [['count',en?/China higher in 6 years, Japan in 4 years/:/中国较高 6 年，日本较高 4 年/],
    ['distance',en?/Absolute gap/:/绝对差距/]]){
    await pick.selectOption(goal)
    const title=await p.locator('#cmp-finding[data-goal='+goal+']').innerText()
    assert.match(title,re)
    assert.equal(await p.locator('.tryYear').count(),0)
    console.log(w,goal,title)
  }
  console.log('PASS homepage → plan → chart → contrast → restore',w)
}
async function cropped(b){
  const p=await page(b,1440,true)
  await p.goto(start.replace('CHN&peer=JPN','JPN&peer=CHN'))
  await p.locator('.tryYear').press('Enter')
  assert.match(await p.locator('#cmp-finding').innerText(),/Japan 1.48%.*China 1.38%.*Japan higher/)
  assert.match(await p.locator('.chartDesk').innerText(),/Original sample notes/)
  await p.locator('.plotWindow').getByRole('button',{name:'Zoom',exact:true}).press('Enter')
  const visible=await p.locator('.cmp-chart svg').evaluate(el=>[el.dataset.from,el.dataset.to])
  assert(visible[0].startsWith('202')&&visible[1].startsWith('2025'))
  const audit=async(name,n)=>{
    const {head,body}=parseCsv(await download(p,name))
    assert.equal(body.length,n)
    for(const row of body){
      const get=k=>row[head.indexOf(k)]
      assert.equal(get('first_iso'),'JPN')
      assert.equal(get('second_iso'),'CHN')
      assert.equal(get('matched_n'),'9')
      assert.equal(get('omitted_year'),'2016')
      assert.equal(get('matched_years').split('|')[0],'2017')
      assert.equal(get('requested'),'2016–2025')
      assert(Math.abs(+get('mean_gap_pp')-.10076910329565451)<1e-11)
      if(name==='Chart CSV')assert.deepEqual([get('visible_from'),get('visible_to')],visible)
    }
    console.log(name,body.length,'raw rows · JPN − CHN +0.10077 pp · n=9')
  }
  console.log('Cropped chart',visible)
  await audit('Chart CSV',2*(2026-Number(visible[0].slice(0,4))))
  await audit('Series CSV',20)
  const html=await download(p,'HTML')
  for(const token of ['Visible dates',...visible,'Trial · excluded 2016 · n = 9','Original shared years','JPN − CHN','Excluded by user'])
    assert(html.includes(token),token)
  await button(p,'Print / Save PDF').click()
  assert.equal(await p.locator('iframe[srcdoc]').first().getAttribute('srcdoc'),html)
  await p.locator('a[href*="plan=economies"]').first().press('Enter')
  await audit('Trial · Annual audit CSV',10)
  console.log('PASS English swapped order, zoomed chart and exact audit in all exports')
}
// Send only the original download bytes to the isolated WebKit harness.
async function archive(b,only=false){
  assert(!process.stdout.isTTY)
  const p=await page(b)
  await p.goto(start)
  for(const trial of [false,true]){
    if(trial)await p.locator('.tryYear').tap()
    await p.locator('.saveFinding').first().click()
    const dialog=p.locator('dialog.judgment')
    await dialog.locator('[name=view]').fill(privateText)
    await button(dialog,trial?'另存为新研究':'确认保存').click()
    await dialog.waitFor({state:'hidden'})
  }
  await p.goto(journal)
  const card=p.locator('.savedFinding').filter({hasText:'独立对照'}).first()
  await button(card,'保留原判').click()
  await card.getByText(/v2 · 保留/).waitFor()
  await p.locator('.localTransfer summary').click()
  await p.locator('.localTransfer label').filter({hasText:'比较与研究判断'}).locator('input').check()
  await p.locator('.localTransfer label').filter({hasText:'剔除一年对照研究'}).locator('input').check()
  const raw=await download(p,'导出迁移文件')
  const {parts}=JSON.parse(raw)
  assert.equal(parts.findings[0].versions[0].evidence.data.total.n,10)
  assert.equal(parts.contrasts[0].versions[1].evidence.data.total.n,9)
  assert.equal(parts.contrasts[0].versions[1].evidence.data.omit,'2016')
  console.error('Chrome 10 + 9 years, three versions, unchanged first archive',Object.keys(parts))
  if(only){assert.deepEqual(errors,[]);process.stdout.write(raw);return}
  const dest=await page(b)
  const transfer=p=>p.locator('.localTransfer')
  const preview=async(p,file=raw)=>{
    await transfer(p).locator('input[type=file]').setInputFiles({name:'synthetic.json',mimeType:'application/json',buffer:Buffer.from(file)})
    await transfer(p).locator('.transferPreview').waitFor()
  }
  await dest.goto(journal)
  await transfer(dest).locator('summary').click()
  await preview(dest)
  await dest.evaluate(key=>{
    const set=Storage.prototype.setItem
    Storage.prototype.setItem=function(k,v){
      if(k===key){Storage.prototype.setItem=set;throw new DOMException('quota','QuotaExceededError')}
      return set.call(this,k,v)
    }
  },contrast)
  const restore=p=>button(transfer(p),'仅恢复新增项')
  await restore(dest).click()
  await transfer(dest).getByText(/未完成/).waitFor()
  assert.equal(await read(dest,contrast),null)
  assert.equal(await read(dest,original),await read(p,original))
  await preview(dest)
  const other=await dest.context().newPage()
  other.on('pageerror',e=>errors.push(e.message))
  await other.goto(journal)
  await transfer(other).locator('summary').click()
  await preview(other)
  await dest.evaluate(key=>new Promise(ready=>{
    navigator.locks.request(key,()=>new Promise(done=>{window.release=done;ready()}))
  }),contrast)
  try{
    await Promise.all([dest,other].map(p=>restore(p).click()))
    await dest.waitForFunction(async key=>(await navigator.locks.query()).pending.filter(l=>l.name===key).length===2,contrast,{polling:50})
  }finally{await dest.evaluate(()=>window.release())}
  const result=await Promise.all([dest,other].map(async p=>{
    await transfer(p).locator('.transferPreview').waitFor({state:'hidden'})
    return transfer(p).getByRole('status').innerText()
  }))
  assert.equal(result.filter(t=>t.includes('未完成')).length,1)
  assert.equal(result.filter(t=>t.includes('已读回核对')&&!t.includes('未完成')).length,1)
  await other.close()
  await dest.reload()
  await dest.locator('.savedFinding').getByText(/v2 · 保留/).waitFor()
  assert.equal(await read(dest,original),await read(p,original))
  assert.equal(await read(dest,contrast),await read(p,contrast))
  await transfer(dest).locator('summary').click()
  await preview(dest)
  assert(await restore(dest).isDisabled())
  await button(transfer(dest),'取消').click()
  const conflict=JSON.parse(raw)
  conflict.parts.contrasts[0].versions[0].view='other local view'
  await preview(dest,JSON.stringify(conflict))
  assert((await transfer(dest).innerText()).includes('0 / 0 / 1 / 0'))
  assert(await restore(dest).isDisabled())
  assert.equal(await read(dest,contrast),await read(p,contrast))
  await button(transfer(dest),'取消').click()
  conflict.parts.contrasts[0].id=conflict.parts.findings[0].id
  delete conflict.parts.findings
  await preview(dest,JSON.stringify(conflict))
  assert((await transfer(dest).innerText()).includes('0 / 0 / 1 / 0'))
  assert(await restore(dest).isDisabled())
  assert.equal(await read(dest,contrast),await read(p,contrast))
  assert.equal(await read(dest,original),await read(p,original))
  assert.deepEqual(errors,[])
  console.error('PASS Chrome quota retry, two real lock contenders, one writer, refreshed both archives, duplicate and same/cross-archive conflict protection')
  process.stdout.write(raw)
}
;(async()=>{
  const b=await chromium.launch({channel:'chrome',headless:true})
  try{
    const stages=process.argv.slice(4)
    if(stages.includes('archive'))return await archive(b,stages.includes('only'))
    for(const [label,fn] of Object.entries({main:stageA,stale:stageB,entry:stageC,cropped,mobile:b=>home(b,390),desktop:b=>home(b,1440)}))if(!stages.length||stages.includes(label)){
      try{await fn(b)}catch(e){
        console.error(label,e.stack?.slice(0,880))
        process.exitCode=1
      }
    }
    assert.deepEqual(errors,[])
  }finally{await b.close()}
})()
