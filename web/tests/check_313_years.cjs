// Browser regression cases for confirmed calendar comparisons and definitions.
// Run with: node tests/check_313_years.cjs <preview-port>
const assert=require('node:assert/strict')
const fs=require('node:fs/promises')
const {chromium}=require('playwright-core')
const {origin,copied,shell}=require('./continuity.cjs')
const {questions,fixtures}=require('./mp313.json')

async function check(browser,width,height){
  const config={viewport:{width,height},locale:'zh-CN',serviceWorkers:'block',hasTouch:width<600,isMobile:width<600}
  const ctx=await browser.newContext(config)
  const requests=[],errors=[]
  try{
    await ctx.route('**/*',route=>{
      const req=route.request(),url=new URL(req.url())
      if(req.method()!=='GET'||url.origin!==origin){errors.push('Unexpected '+url.pathname);return route.abort()}
      if(['/api/comparison','/api/country','/api/research'].includes(url.pathname))requests.push(url)
      return route.continue()
    })
    await ctx.addInitScript(()=>Object.defineProperty(navigator,'clipboard',{value:{writeText:async value=>{window.copiedLink=value}}}))
    const page=await ctx.newPage()
    page.setDefaultTimeout(12000)
    page.on('pageerror',error=>errors.push(error.message))
    const at=s=>page.locator(s)
    const params=()=>new URL(page.url()).searchParams
    const ask=async id=>{
      await page.goto(origin+'/?page=research&guide=1&country=BRA')
      const input=at('.guideAsk input')
      await input.waitFor()
      const count=requests.length
      const item=questions.find(q=>q.id===id)
      await input.fill(item.input)
      await input.press('Enter')
      await at('.guideIssues,.indicatorChoice,.economyOffer').first().waitFor()
      assert.equal(await input.inputValue(),item.input)
      assert.ok(!decodeURIComponent(page.url()).includes(item.input))
      assert.equal(requests.length,count,'no result request before confirmation '+id)
      return item.expected
    }
    const confirm=page.getByRole('button',{name:'确认并查看数据',exact:true})
    for(const [id,warning,action,metric,iso] of [
      ['Q01',/名义 GDP 增速/,/^改查/,'gdp_real_growth','CHN'],
      ['Q02',/城镇调查失业率/,/^改查/,'unemployment_rate','CHN'],
      ['Q03',/瑞士/,/^仅查美国/,'unemployment_rate','USA'],
    ]){
      await ask(id)
      assert.match(await at('.guideIssues').innerText(),warning)
      assert.equal(await confirm.count(),0)
      const before=requests.length
      await page.getByRole('button',{name:'English',exact:true}).click()
      await page.getByRole('button',{name:'中文',exact:true}).click()
      await page.getByRole('button',{name:action}).click()
      await confirm.waitFor()
      assert.equal(requests.length,before)
      await confirm.click()
      await at('.indicatorValues').waitFor()
      assert.equal(params().get('country'),iso)
      assert.equal(params().get('measures'),metric)
      if(id==='Q03')assert.equal(params().get('from'),'2023')
    }
    await ask('Q07')
    assert.ok(await confirm.isDisabled())
    assert.equal(await at('.studyGuide .labInputs select').first().inputValue(),'GBR')
    await ask('Q08')
    await confirm.click()
    await at('.indicatorValues').waitFor()
    assert.match(await at('.indicatorValues strong').innerText(),/3\.64%/)
    await at('.indicatorValues summary').click()
    assert.match(await at('.indicatorValues table').innerText(),/3\.638%/)
    console.log(width,'Q01–03, Q07–08 definitions, consent, blocked future and original value passed')

    const times=(p,start,end)=>assert.deepEqual(['cmp_from','cmp_through','range'].map(k=>p.get(k)),[String(start),String(end),null])
    const csv=async()=>{
      const [dl]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'序列 CSV',exact:true}).click()])
      return (await fs.readFile(await dl.path(),'utf8')).trimEnd().split(/\r?\n/)
    }
    for(const id of ['Q04','Q05','Q06','Q09']){
      const {years:[start,end],mentionedCountries:group,requestedConcept:metric}=await ask(id)
      const link=at('.economyOffer a')
      times(new URL(await link.getAttribute('href'),origin).searchParams,start,end)
      const [res]=await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname==='/api/comparison'),link.click()])
      assert.equal(res.status(),200,id)
      const matrix=await res.json()
      await at('.cmp-chart').waitFor()
      for(const p of [params(),new URL(res.url()).searchParams]){
        times(p,start,end)
        assert.equal(p.get('metric'),metric)
      }
      assert.deepEqual(matrix.countries,group)
      assert.equal(matrix.periods.length,end-start+1)
      assert.deepEqual(matrix.periods.map(p=>Number(p.slice(0,4))),Array.from({length:end-start+1},(_,i)=>start+i))
      assert.equal(await at('.scope [aria-pressed=true]').count(),0)
      assert.equal(await at('.cmp-grid tbody tr').count(),end-start+1)
      assert.equal(await at('.cmp-inspect input').getAttribute('aria-valuetext'),matrix.common.at(-1).slice(0,4))
      if(id==='Q04'){
        const text=await at('.cmp-summary').innerText()
        for(const fragment of ['2023','4.67%','2.60%','2.07'])assert.ok(text.includes(fragment),text)
        assert.equal(await at('.cmp-chart circle').count(),2)
      }else{
        const {columns,rows}=fixtures.cpi
        const expected=rows.filter(r=>r[0]>=start&&r[0]<=end).map(r=>group.map(iso=>r[columns.indexOf(iso)]))
        assert.equal(matrix.common.length,expected.filter(r=>r.every(v=>v!=null)).length)
        for(const [i,row] of expected.entries())for(const [j,v] of row.entries()){
          const actual=matrix.cells[j][i].value
          if(v===null)assert.equal(actual,null)
          else assert.ok(Math.abs(actual-v)<1e-8,id+' '+i+' '+j)
        }
        if(id==='Q05')assert.match(await at('.cmp-coverage').innerText(),/8 年.*中国.*2026.*美国.*2025.*2026/)
        if(id==='Q06'){
          assert.match(await at('.cmp-yearly summary').innerText(),/日本.*德国/)
          const gaps=await at('.cmp-yearly tbody tr td:last-child').allTextContents()
          assert.deepEqual(gaps.map(Number.parseFloat),expected.map(([a,b])=>Number((a-b).toFixed(2))))
        }
      }
      const [header,...lines]=await csv()
      assert.ok(header.includes('summary_gap_rounding'))
      assert.equal(lines.length,2*(end-start+1))
      assert.deepEqual([...new Set(lines.map(s=>s.split('"')[1]))],group)
      const copiedLink=await copied(page)
      times(new URL(copiedLink).searchParams,start,end)
      assert.ok(!decodeURIComponent(copiedLink).includes(questions.find(q=>q.id===id).input))
      const fresh=await browser.newContext(config)
      try{
        const other=await fresh.newPage()
        await other.goto(copiedLink)
        await other.locator('.cmp-chart').waitFor({timeout:12000})
        assert.equal(await other.locator('.cmp-summary').innerText(),await at('.cmp-summary').innerText())
        assert.equal(await other.locator('.cmp-grid').innerText(),await at('.cmp-grid').innerText())
      }finally{await fresh.close()}
      await shell(page,'country')
      await at('.countryLead').waitFor()
      await at('.dataModes [data-view=comparison]').click()
      await at('.cmp-chart').waitFor()
      times(params(),start,end)
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
      console.log(width,id,start,end,matrix.periods.length,'calendar years,',matrix.common.length,'shared, CSV and reopened link passed')
    }
    const route=origin+'/?page=comparison&country=CHN&peer=JPN&metric=unemployment_rate&'
    for(const bad of ['cmp_from=2023','cmp_from=2023&cmp_through=2023&cmp_from=2024','cmp_from=2025&cmp_through=2023',
      'cmp_from=1700&cmp_through=2023','cmp_from=2023&cmp_through=2023&range=All']){
      const count=requests.length
      await page.goto(route+bad)
      await at('[role=alert]').filter({hasText:'比较年份'}).waitFor()
      assert.equal(requests.length,count)
    }
    await at('.scope button').first().click()
    await at('.cmp-chart').waitFor()
    assert.equal(params().get('range'),'5Y')
    assert.ok(!params().has('cmp_from'))
    await at('.cmp-formula summary').click()
    assert.match(await at('.cmp-formula').innerText(),/4\.615.*2\.451.*2\.164/)
    assert.match(await at('.cmp-gap').innerText(),/2\.16/)
    await page.goto(route+'cmp_from=2026&cmp_through=2026')
    await at('#cmp-missing').waitFor()
    assert.equal(await at('.cmp-gap').count(),0)
    assert.equal(await at('.cmp-grid tbody tr').count(),1)
    await page.goto(route+'cmp_from=2023&cmp_through=2023')
    await at('.cmp-chart').waitFor()
    const toggle=at('.cmp-toggle[aria-controls=cmp-countries]')
    if(width===390)await toggle.click()
    for(const iso of ['DEU','USA']){
      await at('#cmp-countries button').filter({hasText:iso}).click()
      await at('.cmp-chart').waitFor()
    }
    await at('.cmp-reference select').selectOption('JPN')
    const deltas=await at('.cmp-reference tbody td:last-child').allTextContents()
    assert.deepEqual(deltas.slice(0,2).map(Number.parseFloat),[2.07,0])
    const before=await csv()
    const clear=at('[data-action=clear]')
    await clear.click()
    await at('.cmp > [role=status]').waitFor()
    const count=requests.length
    await at('[data-action=undo]').click()
    await at('.cmp-chart').waitFor()
    assert.equal(requests.length,count+1)
    assert.deepEqual(await csv(),before)
    await toggle.click()
    assert.ok(await at('#cmp-countries').isHidden())
    assert.match(await at('.cmp-names').innerText(),/中国.*日本.*德国.*美国/)
    await toggle.click()
    assert.ok(await at('#cmp-countries').isVisible())
    assert.deepEqual(errors,[])
    console.log(width,'invalid years, recovery, rounding, reference, collapse and undo passed')
  }finally{await ctx.close()}
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{
    for(const [w,h] of [[390,844],[1440,900]])await check(browser,w,h)
  }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
