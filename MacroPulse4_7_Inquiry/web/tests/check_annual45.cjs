const assert=require('node:assert/strict')
const fs=require('node:fs/promises')
const {chromium}=require('playwright-core')
const {parseCsv}=require('../src/research/localCsv.ts')
const port=Number(process.argv[2]),out=process.argv[3]
assert.ok(Number.isInteger(port)&&port>1024&&port<65536)
const origin='http://127.0.0.1:'+port
async function journey(b,stage){
  const en=stage==='english'||stage==='five-en',compact=stage==='legacy',w=en?1440:compact?320:390
  const p=await b.newPage({viewport:{width:w,height:en?900:compact?680:844},isMobile:!en,hasTouch:!en,
    serviceWorkers:'block',locale:en?'en-US':'zh-CN',reducedMotion:'reduce',colorScheme:en?'dark':'light'})
  const errors=[],api=[]
  const question=en?'Compare the average CPI inflation in Japan and China over the last ten years':'中国和日本过去十年通胀率的平均值谁高？'
  await p.addInitScript(en=>{
    if(en)localStorage.setItem('macropulse.locale.v1','en')
    Object.defineProperty(navigator,'clipboard',{value:{writeText:s=>{window.copied=s}}})
  },en)
  const sparse=stage==='five-gap'||stage==='trial-gap'
  await p.route('**/*',async r=>{
    const req=r.request(),url=new URL(req.url())
    if(url.origin!==origin||req.method()!=='GET'||decodeURIComponent(url.href.replaceAll('+',' ')).includes(question)){
      errors.push('unsafe request '+url.pathname);return r.abort()
    }
    if(url.pathname==='/api/comparison')api.push(url.search)
    // Only this browser context lacks the 2023 China observation. Apply the
    // same missing cell to the overview selector and both comparison screens.
    if(sparse&&['/api/overview','/api/comparison'].includes(url.pathname)){
      const response=await r.fetch({maxRedirects:0}),json=await response.json()
      const keep=t=>!t.startsWith('2023')
      if(url.pathname==='/api/overview'){
        const c=json.economies.find(e=>e.iso==='CHN').cards.find(c=>c.indicator_id==='cpi_inflation')
        c.points=c.points.filter(p=>keep(p.period))
      }else{
        const col=json.periods.findIndex(t=>!keep(t))
        const i=json.countries.indexOf('CHN')
        assert.ok(col>=0&&i>=0)
        json.cells[i][col]={value:null,indexed:null,source:null,missing_reason:'Synthetic gap',state:'no_record',quality_grade:null,evidence_label:null,vintage:null}
        json.common=json.common.filter(keep)
        json.bases=json.bases.filter(keep)
        json.coverage[i].observed--
        json.coverage[i].no_record++
      }
      return r.fulfill({response,json})
    }
    return r.continue()
  })
  p.on('pageerror',e=>errors.push(e.message))
  p.setDefaultTimeout(7000)
  const el=s=>p.locator(s).first()
  const activate=locator=>en?locator.press('Enter'):locator.tap()
  const button=name=>p.getByRole('button',{name,exact:true}).first()
  const goal=async g=>{
    const title=el('#cmp-finding'+(g?'[data-goal="'+g+'"]':''))
    await title.waitFor()
    const txt=await title.innerText()
    console.log(stage,g,txt)
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    return txt
  }
  async function download(name){
    const promise=p.waitForEvent('download')
    await activate(button(name))
    const s=await fs.readFile(await (await promise).path(),'utf8')
    assert.ok(!s.includes(question))
    if(name==='HTML')return s
    const {head,body}=parseCsv(s)
    return body.map(row=>Object.fromEntries(head.map((k,j)=>[k,row[j]])))
  }
  try{
    if(stage==='stale'){
      await p.goto(origin+'/?page=comparison&country=CHN&peer=JPN&metric=cpi_inflation&cmp_from=2016&cmp_through=2025&mp_v=1&mp_goal=mean&mp_time=matched&mp_years=2016,2025')
      await el('.cmp-result[data-valid=false] [role=alert]').waitFor()
      assert.match(await el('.cmp-result [role=alert]').innerText(),/未核实/)
      assert.equal(await p.locator('.cmp-result .mpStrip button,#cmp-finding').count(),0)
      const raw=await download('序列 CSV')
      assert.equal(raw.length,20)
      assert.ok(raw.every(r=>r.audit_status==='unverified'&&r.goal==='mean'&&r.requested_members==='2016|2025'&&r.raw&&!r.matched_n))
      await activate(button('最近 2 个共同年'))
      await goal('mean')
      const checked=await download('当前图 CSV')
      assert.ok(checked.length&&checked.every(r=>r.matched_years==='2024|2025'&&r.matched_n==='2'))
      console.log('unverified series',raw.length,'reselected',checked[0].matched_years)
    }else if(stage==='five'||stage==='five-en'||sparse){
      const calendar=['2021','2022','2023','2024','2025']
      const years=sparse?['2020','2021','2022','2024','2025']:calendar
      const shared=en?'Latest 5 shared years':'最近 5 个共同年'
      const route=(url,g)=>{
        const q=new URL(url,origin).searchParams
        for(const [k,v] of Object.entries({country:'CHN',peer:'JPN',mp_v:'1',mp_time:'matched',mp_goal:g,mp_years:years.join(',')})){
          assert.equal(q.get(k),v,k)
        }
        const lab=q.get('page')==='research'
        assert.equal(q.get(lab?'from':'cmp_from'),years[0])
        assert.equal(q.get(lab?'through':'cmp_through'),'2025')
        assert.equal(q.get(lab?'measure':'metric'),'cpi_inflation')
      }
      async function csv(name,g,mode='matched',lab=false){
        const rows=await download(name)
        const requested=sparse&&mode==='matched'?['2020',...calendar]:calendar
        const matched=requested.filter(y=>!sparse||y!=='2023')
        assert.equal(rows.length,requested.length*(lab?1:2))
        for(const row of rows){
          assert.deepEqual([row.first_iso,row.second_iso,row.time_mode,row.goal,row.requested,row.matched_n,row.matched_years],
            ['CHN','JPN',mode,g,requested[0]+'–2025',String(matched.length),matched.join('|')])
          if(sparse&&(row.year??row.period).startsWith('2023')){
            assert.equal(row.excluded_iso,'CHN')
            assert.equal(row.signed_gap_pp,'')
            if(lab){assert.equal(row.CHN,'');assert.ok(+row.JPN>0)}
          }
        }
        if(lab)assert.deepEqual(rows.map(r=>r.year),requested)
        else for(const iso of ['CHN','JPN']){
          const selected=rows.filter(r=>r.economy===iso)
          assert.deepEqual(selected.map(r=>r.period.slice(0,4)),requested)
          const paired=selected.filter(r=>matched.includes(r.period.slice(0,4)))
          const mean=paired.reduce((sum,r)=>sum+Number(r.raw??r.value),0)/paired.length
          assert.ok(Math.abs(mean-Number(rows[0][iso==='CHN'?'first_mean':'second_mean']))<1e-10)
        }
        console.log(stage,name,g,mode,rows[0].matched_years,rows.length)
      }
      await p.goto(origin+'/?page=comparison&country=CHN&peer=JPN&metric=cpi_inflation&cmp_from=2021&cmp_through=2025&mp_v=1&mp_goal=mean&mp_time=calendar')
      assert.match(await goal('mean'),en?/Japan higher/:/日本更高/)
      await csv(en?'Series CSV':'序列 CSV','mean','calendar')
      await activate(button(shared))
      await p.waitForURL(/mp_years=/)
      await goal('mean')
      route(p.url(),'mean')
      if(stage==='trial-gap'){
        await activate(el('.tryYear'))
        await el('.yearTrial select').selectOption('2021')
        const trial=new URL(p.url()).searchParams
        assert.equal(trial.get('mp_years'),years.join(','))
        assert.equal(trial.get('mp_sample'),years.join(','))
        assert.equal(trial.get('mp_omit'),'2021')
        const rows=await download('当前图 CSV')
        for(const r of rows){
          assert.equal(r.matched_n,'4')
          assert.equal(r.matched_years,'2020|2022|2024|2025')
          assert.equal(r.sample_status,r.period.startsWith('2023')?'missing':r.period.startsWith('2021')?'omitted_by_user':'included')
        }
        await activate(el('a[href*="plan=economies"]'))
        await el('.annualStudy .trialPair').waitFor()
        await activate(button('恢复原样本'))
        await el('.annualStudy .tryYear').waitFor()
        route(p.url(),'mean')
        assert.equal(await el('.economyOffer > .researchChoices button').count(),0)
        const audit=await download('逐年复算 CSV')
        assert(audit.every(r=>r.matched_n==='5'&&r.matched_years===years.join('|')))
        assert(api.every(path=>!path.includes('2016')&&!path.includes('2015')))
        assert.deepEqual(errors,[])
        console.log('PASS trial-gap',years.join(','),rows[0].matched_years,audit[0].matched_years,api)
        return
      }
      await csv(en?'Chart CSV':'当前图 CSV','mean')
      await activate(button(en?'Ask about these dates':'带条件追问'))
      const plan=el('dialog.search .cmdPlan')
      await plan.waitFor()
      const text=await plan.innerText()
      assert.ok(text.includes(shared)&&text.includes(years.join(', ')),text)
      assert.ok(await plan.locator('input[type=checkbox]').isChecked())
      const pick=plan.locator('.goalPicker select')
      assert.equal(await pick.inputValue(),'mean')
      await pick.selectOption('trend')
      const research=plan.locator('a[href*="plan=economies"]')
      route(await research.getAttribute('href'),'trend')
      route(await plan.locator('a.runPlan').getAttribute('href'),'trend')
      await activate(research)
      const lab=el('.annualStudy [data-goal=trend]')
      await lab.waitFor()
      route(p.url(),'trend')
      assert.match(await lab.innerText(),sparse?/2020–2025/ : /2022–2025.*(日本|Japan)/)
      assert.ok((await el('.economyOffer').innerText()).includes(years.join(', ')))
      await el('.economyOffer .goalPicker select').selectOption('count')
      await el('.annualStudy [data-goal=count]').waitFor()
      route(p.url(),'count')
      await csv(en?'Annual audit CSV':'逐年复算 CSV','count','matched',true)
      await activate(el('.economyOffer a[href*="page=comparison"]'))
      assert.match(await goal('count'),en?/China higher in 1 year, Japan in 4 years, 0 ties/:sparse?/中国.*2.*日本.*3/:/中国.*1.*日本.*4/)
      route(p.url(),'count')
      assert.ok(api.every(path=>!path.includes('2016')&&!path.includes('2015')))
    }else if(stage==='single'){
      await p.goto(origin+'/?page=overview&country=CHN&metric=unemployment_rate&range=10Y')
      await el('.lead .interval button:has-text("10年")').tap()
      await p.waitForURL(/opt_calendar=2016-2025/)
      const exportCsv=p.waitForEvent('download')
      await el('button.export').tap()
      const rows=parseCsv(await fs.readFile(await (await exportCsv).path(),'utf8')).body
      assert.equal(rows.length,10)
      assert.equal(rows[0][2].slice(0,4),'2016')
      await el('.compareLink').tap()
      await goal('mean')
      assert.equal(new URL(p.url()).searchParams.get('cmp_from'),'2016')
      await p.goto(origin+'/?page=country&country=USA&metric=gdp_real_growth&range=All')
      await el('.historyRaw').waitFor()
      await el('.scope button:has-text("5年")').tap()
      await p.waitForURL(/opt_calendar=2021-2025/)
      await p.waitForFunction(()=>document.querySelectorAll('.historyRaw').length===5)
      const times=await p.locator('.countrySheet tbody time').allTextContents()
      console.log('single',rows.length,times)
      assert.ok(times.includes('2021')&&times.includes('2025')&&!times.includes('2020'))
    }else if(stage==='survey'){
      await p.goto(origin+'/?page=comparison&country=CHN&metric=internet_users_pct&peer=USA&cmp_from=2016&cmp_through=2025&mp_v=1&mp_time=calendar&mp_goal=count')
      await el('h3[data-goal=count]').waitFor()
      const data=await download('序列 CSV')
      assert.equal(data[0].goal,'count')
      assert.equal(data[0].method,'annual-shared/1')
      console.log('survey',data[0].matched_years)
      await el('.goalPicker select').selectOption('trend')
      await el('h3[data-goal=trend]').waitFor()
      assert.equal(api.length,1)
    }else if(stage==='copy'){
      await p.goto(origin+'/?page=comparison&country=CHN&peer=JPN&metric=cpi_inflation&cmp_from=2016&cmp_through=2025&mp_v=1&mp_goal=mean&mp_time=calendar')
      await goal('mean')
      await el('.catalogBar .copy').tap()
      const copied=await p.evaluate(()=>window.copied)
      assert.ok(copied.includes('mp_goal=mean')&&!decodeURIComponent(copied).includes(question))
      await activate(button('均值排名可靠吗？'))
      await el('.gapDetail details summary').tap()
      assert.equal(await p.locator('.gapDetail tbody tr').count(),10)
      await activate(button('收起并返回'))
      await activate(button('打印 / 存为 PDF'))
      await p.waitForFunction(()=>document.querySelector('iframe')?.srcdoc.includes('中国更高'))
      await el('.goalPicker select').selectOption('trend')
      assert.match(await goal('trend'),/2022–2025.*日本/)
      await p.screenshot({path:out+'/trend-390.png'})
      await el('.goalPicker select').selectOption('distance')
      await goal('distance')
      assert.equal(api.length,1)
      await activate(el('a[href*="plan=economies"]'))
      await el('.annualStudy [data-goal=distance]').waitFor()
      const data=await download('逐年复算 CSV')
      assert.equal(data.length,10)
      assert.equal(data[9].goal,'distance')
      assert.equal(data[9].year,'2025')
      await p.goBack()
      await goal('distance')
    }else if(compact){
      await p.goto(origin+'/?country=CHN&metric=unemployment_rate&range=10Y&page=comparison&peer=USA')
      await goal()
      const old=await download('序列 CSV')
      assert.equal(old[0].matched_n,'11')
      assert.ok(Math.abs(+old[0].mean_gap_pp+.00236)<.0001)
      assert.equal(old[0].matched_years.split('|')[0],'2015')
      console.log('legacy CSV',old[0].local_batch,old[0].matched_years,old[0].mean_gap_pp)
      await activate(button('10年'))
      await goal('mean')
      const fresh=await download('序列 CSV')
      assert.equal(fresh[0].matched_n,'10')
      assert.equal(fresh[0].matched_years.split('|')[0],'2016')
      assert.equal(fresh[0].local_batch,old[0].local_batch)
      console.log('calendar CSV',fresh[0].local_batch,fresh[0].matched_years,fresh[0].mean_gap_pp)
      assert.ok(Math.abs(+fresh[0].mean_gap_pp-.0604)<.0001)
      assert.equal(fresh[0].requested,'2016–2025')
      await el('.researchChoices button').tap()
      await p.waitForURL(/mp_years=/)
      await p.reload()
      await goal('mean')
      assert.equal(new URL(p.url()).searchParams.get('mp_years').split(',').length,10)
      await p.goto(p.url()+'&mp_goal=trend')
      await p.locator('p[role=alert]').first().waitFor()
      assert.equal(await p.locator('#cmp-finding').count(),0)
      console.log('legacy vs calendar',old[0].mean_gap_pp,fresh[0].mean_gap_pp)
    }else{
      await p.goto(origin+'/?page=research&country=USA')
      const box=el('.studyHome input')
      await box.fill(question)
      await box.press('Enter')
      const link=el('.economyOffer a')
      await link.waitFor()
      assert.equal(await el('.goalPicker select').inputValue(),'mean')
      assert.match(await link.getAttribute('href'),/2016.*2025.*mp_goal=mean/)
      await activate(link)
      const mean=await goal('mean')
      assert.match(mean,en?/Japan.*1.32.*China.*1.45.*China higher/:/中国.*1.45.*日本.*1.32.*中国更高/)
      assert.match(await el('.finding41').innerText(),/2016.*(反转|reverses)/)
      await p.screenshot({path:out+'/mean-'+w+'.png'})
      if(!en){
        await activate(el('.saveFinding'))
        const dialog=el('dialog.judgment')
        assert.ok((await dialog.innerText()).includes(question),'original question')
        const reopen=await dialog.locator('a[target="_blank"]').first().getAttribute('href')
        assert.match(reopen,/mp_goal=mean/)
        await dialog.locator('textarea[name=view]').fill('合成判断，核对均值')
        await dialog.locator('textarea[name=condition]').fill('检查剔除单年')
        await activate(button('确认保存'))
        await p.waitForFunction(()=>localStorage.getItem('macropulse.personal.findings.v1')?.includes('检查剔除单年'))
        await p.goto(origin+'/'+reopen)
        await goal('mean')
        for(const name of ['当前图 CSV','序列 CSV']){
          const rows=await download(name)
          assert.equal(rows[0].goal,'mean')
          assert.ok(Math.abs(+rows[0].first_mean-1.44537)<.0001)
          assert.ok(rows.every(r=>r.matched_n==='10'&&r.first_iso==='CHN'&&r.local_batch.startsWith('c30d501ea409')))
          assert.equal(rows.length,20)
        }
        const html=await download('HTML')
        assert.ok(html.includes('中国更高')&&html.includes('annual-distance/1')&&html.includes('2025'))
        await activate(el('.catalogBar .copy'))
        const copied=await p.evaluate(()=>window.copied)
        assert.ok(copied.includes('mp_goal=mean')&&!decodeURIComponent(copied).includes(question))
      }
      for(const kind of ['trend','last','count','distance']){
        await el('.goalPicker select').selectOption(kind)
        const result=await goal(kind)
        if(kind==='trend')assert.match(result,/2022–2025.*(日本|Japan)/)
        if(kind==='last')assert.match(result,/2025.*(日本更高|Japan higher)/)
        if(kind==='count')assert.match(result,en?/Japan.*4.*China.*6/:/中国.*6.*日本.*4/)
      }
      await activate(el('a[href*="plan=economies"]'))
      await el('.annualStudy [data-goal=distance]').waitFor()
      if(!en){
        const data=await download('逐年复算 CSV')
        assert.equal(data.length,10)
        assert.equal(data[9].goal,'distance')
        assert.equal(data[9].year,'2025')
      }
      await p.goBack()
      await goal('distance')
    }
    assert.deepEqual(errors,[])
    console.log('PASS',stage,api)
  }catch(e){
    console.error(stage,p.url(),errors,api,(await p.locator('body').innerText()).slice(0,580),String(e),e.stack?.split('\n').slice(-3))
    process.exitCode=1
  }finally{await p.context().close()}
}
;(async()=>{
  const b=await chromium.launch({channel:'chrome',headless:true})
  try{for(const stage of process.argv.slice(4).length?process.argv.slice(4):['mean','english','legacy'])await journey(b,stage)}
  finally{await b.close()}
})()
