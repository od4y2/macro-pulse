// Run against the local preview. MP4_BATCH points at that build's frozen batch.
const assert=require('node:assert/strict')
const {readFileSync}=require('node:fs')
const {chromium}=require('playwright-core')
const {origin}=require('./continuity.cjs')

// Rebuild the sample from the public source rows, independently of /api/research.
function reference(){
  const {rows}=JSON.parse(readFileSync(process.env.MP4_BATCH||'.cache/batch.json','utf8')).payload
  const china=new Map(),us=new Map()
  for(const row of rows){
    const target=row.country_iso3==='CHN'&&row.source.code==='FP.CPI.TOTL.ZG'?china:
      row.country_iso3==='USA'&&row.source.code==='FEDFUNDS'?us:null
    if(target&&(!target.has(row.period)||target.get(row.period).vintage<row.vintage))target.set(row.period,row)
  }
  const sample=[]
  for(const [date,{value:x}] of china){
    const months=[...us.values()].filter(r=>r.period.slice(0,4)===date.slice(0,4)&&Number.isFinite(r.value))
    if(!Number.isFinite(x)||!months.length)continue
    const n=months.length
    sample.push({date,x,y:months.reduce((s,r)=>s+r.value,0)/n,n})
  }
  assert.ok(sample.length>3)
  const mean=k=>sample.reduce((s,p)=>s+p[k],0)/sample.length
  const a=mean('x'),b=mean('y')
  const cov=sample.reduce((s,p)=>s+(p.x-a)*(p.y-b),0)
  const r=cov/Math.hypot(...sample.map(p=>p.x-a))/Math.hypot(...sample.map(p=>p.y-b))
  return {sample:sample.sort((a,b)=>a.date.localeCompare(b.date)),r}
}

async function check(browser,locale,{sample,r}){
  const zh=locale==='zh'
  const viewport=zh?{width:1440,height:900}:{width:390,height:844}
  const ctx=await browser.newContext({viewport,isMobile:!zh,hasTouch:!zh,reducedMotion:'reduce',serviceWorkers:'block'})
  const errors=[],calls=[]
  await ctx.addInitScript(({locale,origin})=>{
    if(location.origin!==origin)return
    localStorage.setItem('macropulse.locale.v1',locale)
    localStorage.setItem('macropulse.theme.v1',locale==='zh'?'light':'dark')
  },{locale,origin})
  await ctx.route('**/*',route=>{
    const req=route.request(),url=new URL(req.url())
    if(req.method()!=='GET'||url.origin!==origin||/中国的|China’s/.test(decodeURIComponent(url.search))){
      errors.push('Unexpected request '+url.pathname)
      return route.abort()
    }
    if(url.pathname==='/api/research')calls.push(url.searchParams)
    return route.continue()
  })
  const page=await ctx.newPage()
  page.on('pageerror',err=>errors.push(err.message))
  page.setDefaultTimeout(9000)
  const at=s=>page.locator(s)
  const axes=at('.pairAxis select')
  const values=()=>axes.evaluateAll(el=>el.map(s=>s.value))
  const fed=at('.pairPlan .labCheck').filter({hasText:'FEDFUNDS'}).getByRole('checkbox')
  const run=at('.pairPlan button.labPrimary')
  const expected=['CHN','cpi_inflation','USA','policy_rate']
  const countries=zh?/中国.*美国/s:/China.*United States/s
  async function inspect(label){
    await page.evaluate(()=>document.fonts.ready)
    if(process.env.MP4_OUTPUT)await page.screenshot({path:process.env.MP4_OUTPUT+'/cross-'+locale+'-'+label+'.png',animations:'disabled'})
    const bad=await page.evaluate(()=>[document.documentElement,...document.querySelectorAll(
      '.pairPlan,.pairAxis,.pairSteps,.pairedStudy,.pairedStudy button,.pairLegend,.pairNext section,.studyFront'
    )].filter(n=>n.clientWidth&&n.scrollWidth>n.clientWidth+2).map(n=>n.className||n.tagName))
    assert.deepEqual(bad,[],label)
  }
  try{
    await page.goto(origin+'/?page=research&country=JPN')
    const ask=at('.studyHome .guideAsk input')
    if(zh){
      await ask.fill('中国的cpi和美国的policy rate')
      assert.match(await at('.studyPromptNote [role=status]').innerText(),/跨国配对.*中国.*CPI.*美国.*利率/)
    }else await at('.studyPrompts [data-question=cross]').tap()
    await ask.press('Enter')
    await at('.pairPlan').waitFor()
    assert.deepEqual(await values(),expected)
    await inspect('plan')
    if(zh){
      const swap=page.getByRole('button',{name:'互换国家与指标'})
      await swap.click()
      assert.deepEqual(await values(),[...expected.slice(2),...expected.slice(0,2)])
      await swap.click()
      await fed.check()
      await axes.nth(2).selectOption('JPN')
      assert.ok(await run.isDisabled())
      await axes.nth(2).selectOption('USA')
    }
    assert.ok(await run.isDisabled()&&!await fed.isChecked())
    assert.ok(await at('.pairPlan .labCheck input').first().isChecked())
    await fed.check()
    assert.equal(calls.length,0)
    const response=page.waitForResponse(res=>new URL(res.url()).pathname==='/api/research')
    await run.click()
    const data=await (await response).json()
    assert.deepEqual(['country','x','yCountry','y'].map(k=>calls[0].get(k)),expected)
    assert.equal(calls[0].get('annual'),'1')
    assert.equal(data.points?.length,sample.length,data.notice)
    for(const [i,p] of data.points.entries()){
      const {date,x,y,n}=sample[i]
      assert.deepEqual([p.country_iso3,p.y_country_iso3,p.x_period,p.y_period,p.y_aggregation_n],['CHN','USA',date,date,n])
      assert.ok(Math.abs(p.x_value-x)<1e-10&&Math.abs(p.y_value-y)<1e-10,date)
    }
    assert.equal(await at('.pairFinding strong').last().innerText(),r.toFixed(3))
    assert.match(await at('#pair-result').innerText(),countries)
    assert.match(await at('.pairLegend').innerText(),countries)
    await inspect('results')
    await at('.pairViews button').last().click()
    const months=await at('.pairReading tbody tr td:last-child').allInnerTexts()
    assert.deepEqual(months,sample.map(p=>p.n+'/12').reverse())
    await at('.pairNext').getByRole('button',{name:zh?'保存当前视图':'Save current view'}).click()
    const saved=await page.evaluate(()=>JSON.parse(localStorage.getItem('mp4.continue')))
    assert.equal(new URLSearchParams(saved.href).get('yCountry'),'USA')
    await Promise.all([
      page.waitForURL(url=>url.searchParams.get('fromPair')==='1'),
      at('.pairContinue a').click(),
    ])
    await at('#study-next:focus').waitFor()
    for(const [key,value] of Object.entries({mode:'dual',country:'CHN','y-country':'USA',x:expected[1],y:expected[3]})){
      assert.equal(await at('#plan-'+key).inputValue(),value)
    }
    await inspect('lab')
    await at('.studyJumps').getByRole('button',{name:zh?'保存研究方案':'Save study setup'}).click()
    await at('.studyJumps').getByText(zh?'已保存此版本':'Version saved').waitFor()
    const record=await page.evaluate(()=>JSON.parse(localStorage.getItem('macropulse.personal.desk.v2')).research[0])
    assert.equal(JSON.parse(new URLSearchParams(record.route).get('opt_study')).yCountry,'USA')
    if(zh){
      // A one-year lead must keep X in China and Y in the US.
      await at('#study-fields .adjust').click()
      await at('#study-fields input[type=number]').fill('1')
      const rerun=page.waitForResponse(res=>new URL(res.url()).pathname==='/api/research')
      await at('.studySubmit .labPrimary').click()
      const lagged=await (await rerun).json()
      assert.equal(lagged.request.lag_steps,1)
      assert.ok(lagged.points.length>0&&lagged.points.every(p=>p.country_iso3==='CHN'&&p.y_country_iso3==='USA'&&
        Number(p.y_period.slice(0,4))-Number(p.x_period.slice(0,4))===1))
      assert.notEqual(lagged.sampleId,data.sampleId)
      await at('#study-next:focus').waitFor()
    }
    const count=calls.length
    await page.goto(origin+'/')
    const resume=at('.resumeStudy a')
    assert.equal(await resume.getAttribute('href'),saved.href)
    assert.match(await resume.innerText(),/CHN \/ USA/)
    await resume.click()
    await at('.pairPlan').waitFor()
    assert.deepEqual(await values(),expected)
    assert.ok(!await fed.isChecked()&&await run.isDisabled())
    assert.equal(calls.length,count)
    assert.deepEqual(errors,[])
    console.log(locale,viewport.width,sample[0].date,sample.at(-1).date,sample.length,r.toFixed(3),'source values, annual means, chart, lab, save and restore passed')
  }catch(error){
    console.error(locale,errors,await at('main').innerText({timeout:1000}).then(t=>t.slice(0,650)).catch(()=>''))
    throw error
  }finally{await ctx.close()}
}

;(async()=>{
  const inputs=reference()
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{
    for(const lang of ['zh','en'])if(!process.argv[3]||process.argv[3]===lang)await check(browser,lang,inputs)
  }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1})
