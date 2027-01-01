const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const base='http://127.0.0.1:'+Number(process.argv[2])
const output=process.env.MP4_OUTPUT
async function check(browser,name){
  const wide=name!=='direct',width=wide?1440:390
  const p=await browser.newPage({viewport:{width,height:wide?900:844},locale:'zh-CN',hasTouch:!wide,isMobile:!wide,
    serviceWorkers:'block',colorScheme:wide?'dark':'light',reducedMotion:'reduce'})
  p.setDefaultTimeout(6000)
  const pick=s=>p.locator(s).first(),click=s=>wide?pick(s).click():pick(s).tap()
  const errors=[],requests=[]
  p.on('pageerror',e=>errors.push(e.message))
  await p.route('**/*',r=>{
    const req=r.request(),url=new URL(req.url())
    if(url.origin!==base||req.method()!=='GET'){errors.push(url.pathname);return r.abort()}
    if(url.pathname==='/api/comparison')requests.push(url.pathname)
    return r.continue()
  })
  await p.addInitScript(()=>Object.defineProperty(navigator,'clipboard',{value:{writeText:async s=>{window.copied=s}}}))
  const cmp='/?page=comparison&country=JPN&peer=DEU&metric=cpi_inflation&range=10Y'
  const chart=pick('.cmp-chart svg')
  try{
    if(name==='direct'||name==='scoped'){
      await p.goto(base+'/')
      await pick('.marketRow').waitFor()
      const start=Date.now()
      if(wide){
        await pick('.boardBase select').selectOption('JPN')
        await click('#cross-DEU')
        await chart.waitFor()
        await p.goBack()
        await p.waitForFunction(()=>document.activeElement?.id==='cross-DEU')
        assert.equal(await pick('.boardBase select').inputValue(),'JPN')
        await click('#cross-DEU')
        await chart.waitFor()
        await p.keyboard.press('Control+k')
      }else await click('header .search')
      const count=requests.length
      const prompt=wide?'2023':'日本和德国 2023 年的通胀差多少'
      await pick('dialog.search input').fill(prompt)
      await pick('.runPlan').waitFor()
      const dates=p.locator('.cmdPlan input')
      for(const [i,value] of ['JPN','DEU','cpi_inflation'].entries())assert.equal(await p.locator('.cmdPlan select').nth(i).inputValue(),value)
      await dates.first().fill('2024')
      assert.equal(await p.locator('.runPlan').count(),0)
      await dates.first().fill(wide?'2023':'2022')
      assert.equal(requests.length,count)
      await p.screenshot({path:output+'/'+name+'-plan.png'})
      assert.equal(await p.evaluate(()=>document.querySelector('.cmdPlan').scrollWidth>document.querySelector('.cmdPlan').clientWidth+1),false)
      await click('.runPlan')
      await chart.waitFor()
      const params=new URL(p.url()).searchParams
      assert.equal(params.get('cmp_from'),wide?'2023':'2022')
      assert.equal(params.get('cmp_through'),'2023')
      assert.match(await pick('.cmp-gap').innerText(),/德国高出\s*2\.68\s*个百分点/)
      console.log(name,'time through direction reading, including edits and screenshot',Date.now()-start)
      await click('.observedInputs summary')
      const values=await pick('.observedInputs').innerText()
      for(const expected of ['2023','3.268133','5.946436','FP.CPI.TOTL.ZG'])assert.ok(values.includes(expected),values)
      await click('.instrument .viewNotes')
      await pick('.instrument .notebook article').waitFor()
      assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
      assert.equal(requests.length,count+1)
      if(!wide)assert.ok(!await p.evaluate(q=>JSON.stringify([location.href,history.state,localStorage,sessionStorage]).includes(q),prompt))
    }else if(name==='historical'){
      await p.setViewportSize({width:1280,height:800})
      await p.addInitScript(()=>localStorage.setItem('macropulse.locale.v1','en'))
      const group=['USA','JPN','KOR']
      const q=new URLSearchParams({page:'comparison',country:group[0],metric:'youth_unemployment_rate',
        range:'10Y',opt_group:JSON.stringify(group),opt_mode:JSON.stringify('Common period')})
      await p.goto(base+'/?'+q)
      const result=pick('.cmp-result')
      const summary=result.locator('.summaryText')
      await result.locator('.cmp-bars').waitFor()
      assert.match(await summary.innerText(),/fell in Japan/)
      assert.equal(await result.getAttribute('data-shared'),'11')
      assert.match(await result.locator('.cmp-reference small').first().innerText(),/unrounded/)
      const period=result.locator('select').first()
      await period.selectOption('2024-01-01')
      await pick('.cmp-result[data-period="2024-01-01"]').waitFor()
      assert.doesNotMatch(await summary.innerText(),/2025/)
      await p.getByRole('button',{name:'Save current view',exact:true}).click()
      await p.goto(base+'/')
      const resume=pick('.resumeStudy a')
      assert.match(await resume.innerText(),/USA \/ JPN \/ KOR.*Selected 2024/)
      await resume.click()
      await pick('.cmp-result[data-period="2024-01-01"]').waitFor()
      assert.deepEqual(JSON.parse(new URL(p.url()).searchParams.get('opt_group')),group)
      assert.match(await p.locator('.notice').filter({hasText:'Original sample'}).innerText(),
        /Selected year 2024.*1 annual observation per economy.*Same batch/)
      assert.doesNotMatch(await summary.innerText(),/2025/)
      assert.match(await result.locator('.mpStrip b').innerText(),/11 shared years/)
      if(output)await p.screenshot({path:output+'/reopened-2024.png'})
    }else if(name==='backup'){
      await p.addInitScript(()=>localStorage.setItem('macropulse.locale.v1','en'))
      await p.goto(base+'/?page=overview&panel=desk&country=USA')
      await click('[data-tab=backup]')
      assert.match(await pick('.deskInventory').textContent(),/Legacy judgments JSON[\s\S]*exclude 4\.1 judgments/)
    }else if(name==='quarter'){
      await p.goto(base+'/')
      await pick('.marketRow').waitFor()
      await p.keyboard.press('Control+k')
      const question='美国 2025 年第四季度实际 GDP 是多少？'
      await pick('dialog.search input').fill(question)
      await click('[data-search=ask]')
      const target=pick('.guideIssues a[href*="gdp_real_level_usa"]')
      await target.waitFor()
      assert.equal(await pick('.guideAsk input').inputValue(),question)
      await p.locator('.guideIssues strong').filter({hasText:'24,125.479'}).waitFor()
      assert.match(await pick('.guideIssues').innerText(),/2025.*GDPC1.*24,125\.479.*季调年率/s)
      await target.click()
      await pick('.lead .plot svg').waitFor()
      const params=new URL(p.url()).searchParams
      assert.equal(params.get('metric'),'gdp_real_level_usa')
      assert.equal(params.get('country'),'USA')
    }else if(name==='slope'){
      const study={mode:'time_series',x:'gdp_real_growth',y:'unemployment_rate',tx:'level',
        ty:'pp_change',lag:'0',annual:'',start:'1992-01-01',end:'2024-12-31'}
      await p.goto(base+'/?'+new URLSearchParams({page:'research',country:'USA',opt_study:JSON.stringify(study)}))
      const slope=pick('.labFit .pairSlope')
      assert.match(await slope.innerText(),/n = 33.*β = [-−]0\.594/s)
      await click('.labFit [data-check=marked]')
      assert.match(await slope.innerText(),/n = 32.*β = [-−]0\.481/s)
      const [file]=await Promise.all([p.waitForEvent('download'),click('.projectionNote button')])
      const csv=await require('node:fs/promises').readFile(await file.path(),'utf8')
      const lines=csv.trim().split(/\r?\n/), header=lines.shift().split(',')
      const rows=lines.map(l=>Object.fromEntries(l.split(',').map((s,i)=>[header[i],s])))
      assert.equal(rows.length,32)
      assert(rows.every(r=>r.view==='marked'&&!r.y_period.startsWith('2020')))
      assert(Math.abs(Number(rows.find(r=>r.y_period.startsWith('2021')).y_value)+2.706)<1e-9)
      const mean=k=>rows.reduce((s,r)=>s+Number(r[k]),0)/rows.length
      const x=mean('x_value'),y=mean('y_value')
      const beta=rows.reduce((s,r)=>s+(r.x_value-x)*(r.y_value-y),0)/rows.reduce((s,r)=>s+(r.x_value-x)**2,0)
      assert(Math.abs(beta+.48102)<.000005)
      console.log('selected CSV',rows.length,'slope',beta)
      if(output)await p.screenshot({path:output+'/selected-slope.png'})
    }else if(name==='archive'){
      await p.goto(base+'/?page=research&review=1')
      await pick('#review-report input[type=file]').waitFor({state:'attached'})
      await p.goto(base+'/?page=research&edition=2026-12-21-115404-48049e&record=boj%3Apolicy%3A2026-12-18')
      await pick('.evidenceStudy').waitFor()
      assert.match(await pick('.evidenceStudy').innerText(),/boj:policy:2026-12-18/)
    }else if(name==='share'){
      await p.goto(base+cmp)
      await chart.waitFor()
      await chart.press('Home')
      await chart.press('ArrowRight')
      await p.getByRole('button',{name:'从此期',exact:true}).first().click()
      await chart.press('ArrowRight')
      const read=()=>chart.evaluate(c=>[c.dataset.from,c.dataset.to,c.dataset.n,c.dataset.period])
      const state=await read()
      assert.ok(state.every(Boolean))
      await click('.copy')
      const share=await p.evaluate(()=>window.copied)
      assert.ok(new URL(share).searchParams.get('mp_ref').endsWith(state.join('~')))
      await p.getByRole('button',{name:'保存当前视图'}).click()
      assert.equal(new URL(share).search,await p.evaluate(()=>JSON.parse(localStorage.getItem('mp4.continue')).href))
      await p.goto(base+'/')
      await click('.resumeStudy a')
      await chart.waitFor()
      assert.deepEqual(await read(),state)
      await p.goto(share.replace(/mp_ref=[a-f\d]{12}/,'mp_ref=123456789012'))
      await pick('.notice').filter({hasText:'批次已变'}).waitFor()
      console.log(name,state)
    }else if(name==='invalid'){
      for(const url of [cmp+'&metric=bad',cmp.replace('10Y','90Y'),cmp.replace('comparison','country')+'&metric=bad']){
        await p.goto(base+url)
        await pick('[role=alert]').waitFor()
        await pick('.cmp-result,.countryProfile').waitFor()
        assert.equal(await pick('.copy').isDisabled(),true)
        assert.equal(await p.locator('.instrument button').count(),0)
        assert.equal(await p.locator('.cmp-result > .cmp-row button.secondary:enabled,.cmp button.secondary:enabled:has-text("CSV")').count(),0)
      }
    }else throw Error(name)
    assert.deepEqual(errors,[])
    console.log(name,'ok')
  }catch(e){
    await p.screenshot({path:output+'/'+name+'-failed.png'})
    console.error(name,e,errors);process.exitCode=1
  }finally{await p.close()}
}
;(async()=>{
 const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
 try{for(const name of process.argv.slice(3))await check(b,name)}finally{await b.close()}
})()
