// Exercise only named routes. Browser profiles and the only intercepted gap are disposable.
const assert=require('node:assert/strict')
const fs=require('node:fs')
const {chromium}=require('playwright-core')
const {parseCsv}=require('../src/research/localCsv.ts')
const port=+process.argv[2],out=process.argv[3],tasks=process.argv.slice(4)
assert(port>1024&&port<65536&&tasks.length)
const base='http://127.0.0.1:'+port
const q1=base+'/?page=comparison&country=CHN&peer=JPN&metric=cpi_inflation&cmp_from=2016&cmp_through=2025&mp_v=1&mp_goal=mean&mp_time=calendar'
const batch=JSON.parse(fs.readFileSync('../inputs.json')).batch_id
const frozen=JSON.parse(fs.readFileSync((process.env.MP_WORK||'.')+'/.cache/batch.json'))
assert.equal(batch,frozen.batch_id)
const raw={}
for(const r of frozen.payload.rows.filter(r=>r.indicator_id==='cpi_inflation'&&r.frequency==='annual'&&
  r.unit==='percent_per_year'&&r.source.system==='world_bank'&&r.source.code==='FP.CPI.TOTL.ZG'&&
  r.source.verified==='confirmed'&&r.evidence_label==='real').sort((a,b)=>a.vintage.localeCompare(b.vintage))){
  (raw[r.country_iso3]??={})[r.period.slice(0,4)]=r.value
}
const years=Array.from({length:10},(_,i)=>2016+i)
const close=(a,b)=>assert(Math.abs(a-b)<1e-8,a+' vs '+b)
function means(rows){
  const a=rows.reduce((s,r)=>s+ +r[0],0)/rows.length
  const b=rows.reduce((s,r)=>s+ +r[1],0)/rows.length
  return [a,b,a-b]
}
function expected(list,order){return means(list.map(y=>order.map(c=>raw[c][y])))}
async function check(browser,task){
  const en=['swap','missing','invalid'].includes(task)
  const width=['confirm','frame','follow','fit'].includes(task)?320:['five','missing','outside'].includes(task)?390:1440
  const viewport={width,height:width===320?680:width===390?844:900}
  const context=await browser.newContext({locale:en?'en-US':'zh-CN',colorScheme:en?'dark':'light',reducedMotion:'reduce',
    serviceWorkers:'block',acceptDownloads:true,viewport,isMobile:width<760,hasTouch:width<760})
  const p=await context.newPage(),steps=[],faults=[],requests=[]
  const file=s=>out+'/'+task+'-'+s
  const shot=s=>p.screenshot({path:file(s+'.png'),timeout:20000})
  const pairShot=async s=>{
    await p.evaluate(()=>document.fonts.ready)
    await shot(s)
    await p.screenshot({path:file(s+'-full.png'),fullPage:true,timeout:20000})
    steps.push({s,summary:await p.locator('.finding41').first().innerText(),y:await p.evaluate(()=>scrollY)})
  }
  p.setDefaultTimeout(4800)
  p.on('pageerror',e=>faults.push(e.message))
  await p.addInitScript(en=>{
    if(en)localStorage.setItem('macropulse.locale.v1','en')
    Object.defineProperty(navigator,'clipboard',{value:{writeText:async t=>window.copied=t}})
  },en)
  await context.route('**/*',async route=>{
    const req=route.request(),u=new URL(req.url())
    if(u.protocol==='blob:')return route.continue()
    if(req.method()!=='GET'||u.origin!==base||/谁高|日本|performed|average|local-only|private|question|view=/i.test(decodeURIComponent(u.search))){
      faults.push('request '+u.pathname);return route.abort()
    }
    if(u.pathname.startsWith('/api/'))requests.push(u.pathname+u.search)
    if(task==='missing'&&['/api/comparison','/api/overview'].includes(u.pathname)){
      const response=await route.fetch(),json=await response.json()
      if(json.economies){
        const card=json.economies.find(c=>c.iso==='CHN').cards.find(c=>c.indicator_id==='cpi_inflation')
        card.points=card.points.filter(r=>!r.period.startsWith('2023'))
      }else{
        const idx=json.periods.findIndex(s=>s.startsWith('2023'))
        if(idx>=0){
          const cell=json.cells[json.countries.indexOf('CHN')][idx]
          Object.assign(cell,{value:null,indexed:null,state:'source_no_data',missing_reason:'synthetic test gap'})
          const series=json.coverage.find(r=>r.country==='CHN')
          series.observed--;series.source_no_data++
          json.common=json.common.filter(s=>!s.startsWith('2023'))
        }
      }
      return route.fulfill({response,json})
    }
    return route.continue()
  })
  const el=s=>p.locator(s).first()
  const press=s=>width>760?el(s).press('Enter'):el(s).tap()
  const goal='.cmp-result > .researchChoices select'
  const title=async(re,kind)=>{
    const value=await el(kind?'#cmp-finding[data-goal='+kind+']':'#cmp-finding').innerText()
    assert.match(value,re)
    steps.push({title:value,url:p.url()})
  }
  const board=async(tag,regex)=>{
    const text=await el('.trialPair').innerText()
    assert.match(text,regex)
    steps.push({tag,text,url:p.url()})
    await shot(tag)
  }
  const focus=s=>p.waitForFunction(s=>document.activeElement.matches(s),s)
  const box=async selector=>el(selector).evaluate(node=>{
    const {x,y,width,height}=node.getBoundingClientRect()
    return {x,y,width,height,visible:[1,height-1].every(dy=>node.contains(document.elementFromPoint(x+width/2,y+dy)))}
  })
  const click=async name=>p.getByRole('button',{name,exact:true}).first().click()
  async function download(name,tag,extension='csv'){
    const pending=p.waitForEvent('download')
    await click(name)
    const dl=await pending
    const path=file(tag+'.'+extension)
    await dl.saveAs(path)
    const text=fs.readFileSync(path,'utf8')
    assert(text.includes(batch)&&!/private|local-only/.test(text))
    if(extension!=='csv')return text
    const {head,body}=parseCsv(text)
    steps.push({tag,length:body.length,filename:dl.suggestedFilename()})
    return body.map(row=>Object.fromEntries(head.map((k,i)=>[k,row[i]])))
  }
  async function files(tag,{order=['CHN','JPN'],omit='',cut=2016,first=2016}={}){
    const source=years.filter(y=>y>=first)
    const all=source.filter(y=>String(y)!==omit)
    const [a,b,gap]=expected(all,order)
    for(const kind of ['chart','series','audit']){
      const names=en?['Chart CSV','Series CSV','Annual audit CSV']:['当前图 CSV','序列 CSV','逐年复算 CSV']
      const rows=await download(names[['chart','series','audit'].indexOf(kind)],tag+'-'+kind)
      const audit=kind==='audit'
      assert.equal(rows.length,kind==='chart'?(2026-Math.max(cut,first))*2:source.length*(audit?1:2))
      const inputs=[]
      for(const row of rows){
        const year=Number((row.period??row.year).slice(0,4))
        assert.equal(row.omitted_year,omit)
        assert.equal(row.sample_status,String(year)===omit?'omitted_by_user':'included')
        assert.equal(row.matched_years,all.join('|'))
        assert.equal(row.gap_formula,order.join(' - '))
        assert.equal(row.goal,'mean')
        assert.equal(row.source,'World Bank FP.CPI.TOTL.ZG')
        assert(row.vintage||row.vintage_a&&row.vintage_b)
        assert.equal(+row.matched_n,all.length)
        close(+row.first_mean,a);close(+row.second_mean,b);close(+row.mean_gap_pp,gap)
        if(String(year)!==omit){
          close(+row.signed_gap_pp,raw[order[0]][year]-raw[order[1]][year])
          close(+row.absolute_gap_pp,Math.abs(+row.signed_gap_pp))
        }
        if(audit){
          order.forEach(c=>close(+row[c],raw[c][year]))
          if(String(year)!==omit)inputs.push(order.map(c=>+row[c]))
        }else close(+row.raw,raw[row.economy][year])
        if(first===2021){
          const orig=JSON.parse(row.original_year_first_second_vintages)
          assert.deepEqual(orig.map(r=>+r[0]),years)
          close(means(orig.map(r=>r.slice(1,3)))[2],+row.original_mean_gap)
        }
      }
      if(audit)means(inputs).forEach((v,i)=>close(v,[a,b,gap][i]))
    }
    const html=await download('HTML',tag,'html')
    assert(html.includes(order.join(' − '))&&html.includes('class="signedGap"'))
    if(omit){
      assert(html.includes(en?'Trial · excluded 2016 · n = 9':'对照样本 · 仅剔除 2016 · n = 9'))
      assert.equal(html.split(en?'Excluded by user':'对照剔除').length-1,2)
    }else assert(!html.includes('data-gap-excluded=')&&!html.includes('omitted_by_user'))
    if(cut>first)assert(html.includes(cut+'-01-01'))
    if(first===2021)assert(html.includes('n = 10')&&html.includes('n = 5'))
    await p.evaluate(()=>document.querySelectorAll('iframe[srcdoc]').forEach(frame=>frame.dataset.previous='true'))
    await click(en?'Print / Save PDF':'打印 / 存为 PDF')
    const actual=await p.locator('iframe[srcdoc]:not([data-previous])').first().getAttribute('srcdoc')
    fs.writeFileSync(file(tag+'-print.html'),actual)
    assert.equal(actual,html)
    steps.push({tag,order,a,b,gap,selected:all,htmlEqualsPrintSource:true})
  }
  async function copy(){
    await el('button.copy').click()
    await p.waitForFunction(()=>window.copied)
    const href=await p.evaluate(()=>window.copied)
    const url=new URL(href)
    assert.equal(url.origin,base)
    assert(url.searchParams.get('mp_ref').startsWith(batch.slice(0,12)))
    assert(!/question|asked|note|view=/.test(href))
    steps.push({copy:href})
    return href
  }
  const report={task,viewport,browser:browser.version(),en,batch,requests,steps,faults}
  const trialFocus=async()=>{
    await press('.tryFive')
    await focus('.restoreFive')
  }
  try{
    if(task==='manual'||task==='confirm'){
      await p.goto(base)
      await el('.topicTabs').waitFor()
      await p.keyboard.press('Control+k')
      const field=el('dialog.search input')
      const plan='dialog.search .cmdPlan'
      const link=plan+' a.runPlan'
      if(task==='manual'){
        await field.fill('中日谁表现好')
        await el(plan+' [role=alert]').waitFor()
        assert.equal(await el(plan+' .goalPicker select').inputValue(),'')
        assert.equal(await p.locator(link).count(),0)
        await p.locator(plan+' select').nth(2).selectOption('cpi_inflation')
        await el(plan+' .goalPicker select').selectOption('trend')
        await el(link).waitFor()
        await field.fill('中国过去十年平均通胀率谁高')
        await el(plan+' [role=alert]').waitFor()
        assert.equal(await p.locator(plan+' select').nth(1).inputValue(),'')
        await p.locator(plan+' select').nth(1).selectOption('JPN')
        await el(link).waitFor()
        steps.push({partial:await el(link).getAttribute('href')})
        await field.fill('去掉 2016')
        await el('dialog.search [role=status]').waitFor()
        assert.equal(await p.locator(link).count(),0)
      }
      await field.fill('中日过去十年平均通胀率谁高')
      await el(link).waitFor()
      const check=await box(link),cancel=await box('dialog.search .panelHead button')
      steps.push({check,cancel})
      await shot('plan')
      assert(check.visible&&cancel.visible)
      if(task==='manual'){
        await press(link)
        await title(/中国 1.45%.*日本 1.32%.*中国更高/,'mean')
        for(const [k,re] of [['trend',/2016–2021 中国每年更高.*2022–2025 日本每年更高/],['last',/2025.*日本更高/],
          ['count',/中国较高 6 年，日本较高 4 年，持平 0 年/],['distance',/2.127.*3.113/]]){
          await el(goal).selectOption(k)
          await title(re,k)
        }
      }
    }else if(task==='swap'||task==='files'){
      await p.goto(q1)
      if(task==='files'){
        await el('.signedGap').waitFor()
        const samples=years.map(y=>({omit:y,means:expected(years.filter(t=>t!==y),['CHN','JPN'])}))
        const flipped=samples.filter(x=>x.means[2]<-.005).map(x=>x.omit)
        steps.push({samples,flipped})
        assert((await el('.researchChoices .tryYear').locator('..').innerText()).includes('逐年剔除 10 次，排序反转 '+flipped.length+' 次'))
        await pairShot('original')
      }
      await press('.tryYear')
      await focus('.yearTrial select')
      if(task==='files'){
        assert.match(await el('.yearTrial').innerText(),/排序反转/)
        await pairShot('omitted')
      }
      const omit='2016'
      const marks=await el('.signedGap').locator('[data-gap]').evaluateAll(rows=>rows.map(n=>+n.dataset.gap))
      assert.equal(marks.length,9)
      marks.forEach((v,i)=>close(v,raw.CHN[2017+i]-raw.JPN[2017+i]))
      assert.equal(await p.locator('[data-gap-excluded]').count(),1)
      assert.equal(await p.locator('.cmp-chart [data-series] [data-omit]').count(),2)
      await el('.cmp-chart svg').scrollIntoViewIfNeeded()
      await shot('gap')
      if(task==='files'){
        await files('omit',{omit})
        for(const y of ['2021','2025']){
          await el('.yearTrial select').selectOption(y)
          const gap=expected(years.filter(t=>String(t)!==y),['CHN','JPN'])[2]
          assert((await el('.yearTrial').innerText()).includes(Math.abs(gap)<.005?'无法确认反转':gap<0?'排序反转':'排序不变'))
          const paths=await p.locator('[data-series]>path').evaluateAll(nodes=>nodes.map(n=>n.getAttribute('d')))
          if(y==='2021')assert(paths.every(d=>d.split('M').length===3))
          const gaps=await el('.signedGap').locator('[data-gap]').count()
          assert.equal(gaps,9)
          assert.equal(await el('[data-gap-excluded]').getAttribute('data-gap-excluded'),y)
          steps.push({omit:y,gaps,paths,gap})
        }
        await press('.yearTrial button')
        await focus('.tryYear')
        await pairShot('restored')
        await files('restore')
      }else{
        await press('.reverseOrder')
        await title(/Japan 1.48%.*China 1.38%.*Japan higher/,'mean')
        const reverse=await el('.signedGap').locator('[data-gap]').evaluateAll(rows=>rows.map(n=>+n.dataset.gap))
        assert.deepEqual(reverse,marks.map(n=>-n))
        await el('.cmp-chart svg').press('End')
        await click('Zoom')
        const from=await el('.cmp-chart svg').getAttribute('data-from')
        steps.push({marks,reverse,from})
        await shot('reverse')
        assert.equal(from,'2020-01-01')
        await files('zoom',{omit,cut:2020,order:['JPN','CHN']})
      }
    }else if(task==='five'||task==='missing'){
      await p.goto(q1)
      await el('.tryFive').waitFor()
      const frame=async()=>el('.cmp-chart svg').evaluate(n=>[n.dataset.period,n.dataset.from,n.dataset.to])
      if(task==='five'){
        await el('.cmp-chart svg').press('End')
        await click('放大')
        await el('.cmp-chart svg').press('ArrowLeft')
      }
      const before=await frame()
      await trialFocus()
      if(task==='five'){
        await title(/2021–2025.*0.69%.*2.29%.*日本更高/,'mean')
        await board('five',/n = 10[\s\S]*n = 5[\s\S]*中国较高 1 年，日本较高 4 年/)
        assert.equal(await p.locator('.tryYear').count(),0)
        await files('calendar',{first:2021})
        await press('.restoreFive')
        await focus('.tryFive')
        const after=await frame()
        assert.deepEqual(after,before)
        steps.push({restore:true,before,after})
        await title(/1.45%.*1.32%/,'mean')
        await shot('restore')
      }else{
        await board('calendar',/n = 9[\s\S]*n = 4/)
        assert((await el('.summaryText').innerText()).includes('2023'))
        assert.equal(new URL(p.url()).searchParams.get('cmp_from'),'2021')
        await p.getByRole('button',{name:/Latest 5 shared years/}).first().tap()
        await board('matched',/n = 9[\s\S]*n = 5/)
        const href=await copy()
        assert.equal(new URL(href).searchParams.get('mp_years'),'2020,2021,2022,2024,2025')
        await p.goto(href)
        await el('.restoreFive').waitFor()
        await click('Ask about these dates')
        const back=await el('.cmdPlan .runPlan').getAttribute('href')
        steps.push({follow:back})
        assert(new URLSearchParams(back).has('mp_origin'))
        await p.keyboard.press('Escape')
        await press('.findingNext a[href*="plan=economies"]')
        await el('.economyResult .restoreFive').waitFor()
        assert.equal(new URL(p.url()).searchParams.get('mp_n'),'5')
        await p.goBack()
        await el('.restoreFive').waitFor()
        await press('.restoreFive')
        await focus('.tryFive')
        assert.equal(new URL(p.url()).searchParams.get('cmp_from'),'2016')
        await p.goto(href)
        await el(goal).selectOption('trend')
        await title(/2020–2025/,'trend')
        assert((await el('.researchChoices').innerText()).includes('Latest 5'))
      }
    }else if(task==='invalid'){
      for(const extra of ['&mp_ref=bbbbbbbbbbbb~2016~2025~10,10','&mp_goal=trend','&mp_v=1','&mp_n=5','&mp_omit=2025']){
        await p.goto(q1+extra)
        const reason=await el('[role=alert]').innerText()
        assert.equal(await p.locator('#cmp-finding,.saveFinding,.instrument button').count(),0)
        steps.push({extra,reason})
      }
    }else if(task==='print'){
      await p.goto(q1)
      await press('.tryYear')
      await click('打印 / 存为 PDF')
      const docs=p.locator('iframe[srcdoc]')
      const first=await docs.first().getAttribute('srcdoc')
      assert(first.includes('对照样本 · 仅剔除 2016'))
      await el('.yearTrial select').selectOption('2025')
      await press('.yearTrial button')
      await focus('.tryYear')
      const current=await download('HTML','restored','html')
      await click('打印 / 存为 PDF')
      const source=await docs.nth(1).getAttribute('srcdoc')
      assert(!source.includes('对照样本'))
      assert.equal(source,current)
      steps.push({htmlEqualsSecondPrintSource:true})
    }else if(task==='fit'){
      await p.goto(q1)
      await el('.signedGap').waitFor()
      await press('.tryYear')
      await focus('.yearTrial select')
      await el('.cmp-inspect input').press('Home')
      await p.waitForFunction(()=>document.querySelector('.cmp-chart svg').dataset.period.startsWith('2016'))
      const svg=el('.cmp-chart svg')
      await svg.evaluate(n=>n.scrollIntoView({block:'center',behavior:'instant'}))
      const stats=await svg.evaluate(n=>{
        const {left,right}=n.getBoundingClientRect()
        const labels=Array.from(n.querySelectorAll('.signedGap > text')).map(t=>{
          const b=t.getBoundingClientRect()
          return {text:t.textContent,left:b.left,right:b.right}
        })
        return {left,right,labels}
      })
      steps.push(stats)
      await shot('label')
      assert(stats.labels[0].right+4<stats.labels[1].left)
      assert(stats.labels.every(l=>l.left>=stats.left&&l.right<=stats.right))
      assert(stats.labels[1].text.includes('× 2016'))
      const summary=await el('.trialPair').innerText()
      assert.match(summary,/n = 10[\s\S]*n = 9/)
      await files('fitted',{omit:'2016'})
    }else if(task==='follow'){
      await p.goto(q1)
      await press('.tryYear')
      await click('按原样本追问')
      const check=await box('dialog.search .cmdPlan .runPlan'),cancel=await box('dialog.search .panelHead button')
      await shot('320')
      const href=await el('dialog.search .cmdPlan .runPlan').getAttribute('href')
      steps.push({check,cancel,href})
      assert(check.visible&&cancel.visible)
      const q=new URLSearchParams(href)
      assert.deepEqual(['country','peer','metric','mp_v','mp_omit','cmp_from','cmp_through'].map(k=>q.get(k)),
        ['CHN','JPN','cpi_inflation','1',null,'2016','2025'])
      await p.keyboard.press('Escape')
      await el('dialog.search').waitFor({state:'hidden'})
      steps.push({returnedTo:await p.evaluate(()=>document.activeElement.innerText?.slice(0,55))})
      assert.equal(await el('.yearTrial select').inputValue(),'2016')
    }else if(task==='frame'){
      await p.goto(q1)
      const svg='.cmp-chart svg'
      await el(svg).waitFor()
      const chart=async()=>el(svg).evaluate(n=>({from:n.dataset.from,to:n.dataset.to,year:n.dataset.period,
        bars:Array.from(n.querySelectorAll('[data-gap]'),b=>+b.getAttribute('data-gap'))}))
      const move=async y=>{
        await el('.cmp-inspect input').focus()
        await p.keyboard.press(y===2025?'End':'Home')
        if(y!==2025)for(let i=2016;i<y;i++)await p.keyboard.press('ArrowRight')
        await p.waitForFunction(y=>document.querySelector('.cmp-chart svg').dataset.period.startsWith(y),String(y))
      }
      await move(2019)
      const begin=await chart()
      assert.equal(begin.year,'2019-01-01')
      await press('.tryYear')
      await focus('.yearTrial select')
      await move(2025)
      await click('放大')
      await el(svg+'[data-from]').waitFor()
      const interim=await chart()
      const rows=await download('逐年复算 CSV','trial')
      assert.equal(rows.length,10)
      assert(rows.every(r=>r.matched_n==='9'&&r.goal==='mean'))
      assert.equal(rows[0].sample_status,'omitted_by_user')
      assert.equal(rows[0].year,'2016')
      assert.equal(rows[0].gap_formula,'CHN - JPN')
      await press('.yearTrial button')
      await focus('.tryYear')
      await p.waitForFunction(()=>!document.querySelector('.cmp-chart svg').dataset.from)
      const restored=await chart()
      steps.push({begin,interim,restored})
      assert.deepEqual(restored,begin)
      await el(svg).evaluate(n=>n.scrollIntoView({block:'center',behavior:'instant'}))
      await shot('restored')
      const current=await download('逐年复算 CSV','restored')
      assert.deepEqual(current.map(r=>r.matched_n),Array(10).fill('10'))
      assert(current.every(r=>r.sample_status==='included'&&r.omitted_year===''))
    }else if(task==='rates'){
      for(const metric of ['gdp_real_growth','unemployment_rate','youth_unemployment_rate']){
        await p.goto(q1.replace('cpi_inflation',metric).replace('2016','2022'))
        await press('.tryYear')
        const years=await p.locator('.yearTrial select option').allTextContents()
        assert(years.length>=3,metric)
        for(const y of [years[0],years[1],years.at(-1)]){
          await el('.yearTrial select').selectOption(y)
          const table=await download('逐年复算 CSV',metric+y)
          assert.equal(table.filter(r=>r.sample_status==='omitted_by_user').length,1)
          assert.equal(table.find(r=>r.sample_status==='omitted_by_user').year,y)
          const included=table.filter(r=>r.sample_status==='included')
          const [a,b,gap]=means(included.map(r=>[r.CHN,r.JPN]))
          assert.equal(included.length,years.length-1)
          assert(table.every(r=>+r.matched_n===included.length))
          close(+table[0].first_mean,a);close(+table[0].second_mean,b);close(+table[0].mean_gap_pp,gap)
          steps.push({metric,y,n:included.length,a,b,gap})
        }
      }
    }else if(task==='limits'){
      await p.goto(q1.replace('2016','2024'))
      await title(/2024–2025/,'mean')
      assert.equal(await p.locator('.tryYear,.tryFive').count(),0)
      await p.goto(q1.replace('2016','2025').replace('mean','trend'))
      await title(/2025.*日本更高/,'last')
      assert.match(await el('.summaryText').innerText(),/仅该年可比/)
      await p.goto(q1.replace('JPN','USA').replace('cpi_inflation','internet_users_pct'))
      await el('h3[data-goal=mean]').waitFor()
      assert.equal(await p.locator('.tryYear,.tryFive').count(),0)
      const rows=await download('序列 CSV','survey')
      assert.equal(rows[0].method,'annual-shared/1')
      assert.equal(rows[0].goal,'mean')
      await el(goal).selectOption('count')
      await el('h3[data-goal=count]').waitFor()
      await el(goal).selectOption('trend')
      await el('h3[data-goal=trend]').waitFor()
      assert.equal(requests.filter(s=>s.startsWith('/api/comparison')&&s.includes('internet_users_pct')).length,1)
      steps.push({surveyYears:rows[0].matched_years})
    }else if(task==='outside'){
      // V5 interaction absent in v1: retain a date outside both 5Y cards, then open the comparison.
      const entry=base+'/?story=jobs&country=CHN&year=2023&jobEnd=2025&jobFollow=1'
      const date='2018-01-01'
      const fields=['.boardToolbar select:first-child','.boardToolbar select:last-child','.boardOptions select:first-child','.boardOptions select:last-child','.boardBase select']
      const values=['cpi_inflation','5Y',date,'fall','JPN']
      const state=()=>Promise.all(fields.map(s=>el(s).inputValue()))
      await p.goto(entry)
      for(const i of [0,2,1,3,4])await el(fields[i]).selectOption(values[i])
      assert.deepEqual(await state(),values)
      const numbers=async()=>Promise.all(['JPN','CHN'].map(c=>el('#asset-'+c+' b').innerText()))
      const shown=await numbers()
      for(const [i,iso] of ['JPN','CHN'].entries())assert(Math.abs(parseFloat(shown[i])-raw[iso][2018])<.0051)
      const cross='#cross-CHN'
      const guide=await el('#macro-board').innerText()
      await el(cross).evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}))
      const y=await p.evaluate(()=>scrollY)
      steps.push({guide,values,shown,y})
      await shot('open')
      await press(cross)
      await el('.cmp-bars').waitFor()
      const pair=new URL(p.url())
      const vals=await p.locator('.cmp-bars > div strong').evaluateAll(els=>els.map(e=>+e.title))
      const selected=await el('.cmp-result').getAttribute('data-period')
      steps.push({url:p.url(),vals,selected})
      assert.equal(pair.searchParams.get('range'),'All')
      assert.equal(selected,date)
      close(vals[0],raw.JPN[2018]);close(vals[1],raw.CHN[2018])
      await el('.cmp-bars').evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}))
      await shot('pair')
      await p.goBack()
      await focus(cross)
      const restored=await state(),delta=await p.evaluate(y=>Math.abs(scrollY-y),y)
      steps.push({restored,delta,focus:await p.evaluate(()=>document.activeElement.id),url:p.url()})
      await shot('return')
      assert.deepEqual(restored,values)
      assert.deepEqual(await numbers(),shown)
      assert.equal(p.url(),entry)
      assert(delta<5)
    }else if(task==='basis'){
      await p.goto(q1)
      await press('.tryYear')
      await focus('.yearTrial select')
      const svg=el('.cmp-chart svg')
      await svg.evaluate(n=>n.scrollIntoView({block:'center',behavior:'instant'}))
      const b=await svg.boundingBox()
      await p.mouse.click(b.x+b.width*.35,b.y+b.height*.23)
      await p.waitForFunction(()=>!document.querySelector('.cmp-chart svg').dataset.period.startsWith('2025'))
      const point=await svg.getAttribute('data-period')
      assert.equal(new URL(p.url()).searchParams.get('mp_omit'),'2016')
      assert.match(await el('.trialPair').innerText(),/n = 9/)
      await click('指数化')
      await el('.cmp-result[data-view=Indexed]').waitFor()
      const note=await el('.cmp-result').innerText()
      assert.match(note,/无法建立可比指数/)
      assert.equal(await p.locator('.signedGap,.yearTrial').count(),0)
      steps.push({point,trialSample:9,blocked:note.slice(0,170)})
      await p.goto(q1.replace('JPN','USA').replace('cpi_inflation','internet_users_pct'))
      await click('指数化')
      const basis=el('.cmp-result[data-view=Indexed] label select')
      await basis.waitFor()
      const next=await basis.locator('option').nth(1).getAttribute('value')
      await basis.selectOption(next)
      await p.waitForFunction(v=>document.querySelector('.cmp-result')?.dataset.base===v,next)
      const rows=await download('当前图 CSV','rebased')
      assert(rows.every(r=>r.base===next&&r.unit==='index'&&!r.omitted_year))
      for(const r of rows.filter(r=>r.value))close(+r.value,100*(+r.raw)/(+r.base_value))
      steps.push({next,verified:rows.filter(r=>r.value).length})
    }else if(task==='legacy'){
      const whole=base+'/?country=CHN&metric=unemployment_rate&range=10Y&page=comparison&peer=USA'
      for(const [url,n,diff] of [[whole,11,-.0023636364],[whole.replace('10Y','5Y'),6,null],[q1.replace('JPN','USA').replace('cpi_inflation','unemployment_rate'),10,.0604]]){
        await p.goto(url)
        const answer=await el('.finding41').innerText()
        if(n===11){
          const saved=process.env.MP_PRIOR_11
          if(!saved)assert.match(answer,/均值近似持平/)
          await click('均值排名可靠吗？')
          assert.match(await el('.gapDetail').innerText(),/逐年剔除 11 次，排序反转 0 次/)
          await press('.gapDetail summary')
          const checks=await el('.gapDetail tbody').locator('tr').allTextContents()
          const parsed=saved?parseCsv(fs.readFileSync(saved,'utf8')):null
          const rows=parsed?parsed.body.map(row=>Object.fromEntries(parsed.head.map((k,i)=>[k,row[i]]))):await download('逐年复算 CSV','n11')
          assert.equal(checks.length,n)
          assert(rows.every(r=>r.local_batch===batch&&r.goal==='recent'&&r.time_mode==='legacy'))
          if(!saved){assert.equal(rows.length,n);close(+rows[0].mean_gap_pp,diff)}
          for(const [i,r] of rows.entries()){
            const gap=means(rows.filter(s=>s.year!==r.year).map(s=>[s.CHN,s.USA]))[2]
            assert.equal(checks[i].slice(0,4),r.year)
            assert(Math.abs(+checks[i].slice(4)-gap)<5.1e-7)
          }
          steps.push({checks,reused:!!saved})
          await shot('close')
        }else{
          const rows=await download('逐年复算 CSV','n'+n)
          assert.equal(rows.length,n)
          if(diff!=null)close(+rows[0].mean_gap_pp,diff)
        }
        steps.push({n,diff,answer})
      }
    }else throw Error('unknown case')
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    assert.deepEqual(faults,[])
    report.pass=true
    console.log('PASS',task,steps.length)
  }catch(err){
    report.failure=err.stack.slice(0,1400)
    console.error('FAIL',task,report.failure)
    await shot('failed')
    process.exitCode=1
  }finally{
    fs.writeFileSync(file('result.json'),JSON.stringify(report,null,2))
    await context.close()
  }
}
;(async()=>{
  fs.mkdirSync(out,{recursive:true})
  const b=await chromium.launch({channel:'chrome',headless:true})
  try{for(const task of tasks)await check(b,task)}finally{await b.close()}
})()
