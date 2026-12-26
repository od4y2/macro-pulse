// node tests/check_mp4_plot.cjs <port> [comparison overview country pair lab factors policy briefing daily]
// The optional names resume just the affected steps. Use a disposable, isolated MP4 server.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const {readFile}=require('node:fs/promises')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<=65535)
const origin='http://127.0.0.1:'+port

// The archive has no per-point dates for this series. Only the last day is known.
function syntheticIssue(){
  const day='2026-01-09',edition='2026-01-10-080000-abcdef'
  const entry={id:'synthetic-sofr',source:'demo',org:'Synthetic',region:'美国',topic:'SOFR',day,
    title:'Synthetic SOFR',fact:'Synthetic observations',why:'Test',caveat:'Synthetic',next:'Test',urls:[],
    metric:'sofr',values:{},trend:[17,3,8,0,12],metrics:[],first:day,badge:'新增',stale:false}
  return {edition,stamp:'2026-01-10 08:00',made:day,status:'合成演示',baseline:false,lead:entry.fact,entries:[entry],
    major:[entry.id],signals:[],links:[],sources:[{key:'demo',name:'Synthetic',status:'ok',count:1,detail:''}],
    tracking:[],history:[{label:day,file:edition+'.json'}],latest:edition,failed:false,new_count:1,revised_count:0}
}

async function run(browser){
  const page=await browser.newPage({viewport:{width:390,height:844},hasTouch:true,locale:'zh-CN',
    reducedMotion:'reduce',serviceWorkers:'block',acceptDownloads:true})
  page.setDefaultTimeout(12000)
  const errors=[],calls=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.route('**/*',route=>{
    const req=route.request(),url=new URL(req.url())
    if(url.origin!==origin||req.method()!=='GET'){
      errors.push('Unexpected '+req.method()+' '+url.pathname)
      return route.abort()
    }
    if(url.pathname==='/api/daily')return route.fulfill({json:syntheticIssue()})
    if(['/api/comparison','/api/research'].includes(url.pathname))calls.push(url.pathname)
    return route.continue()
  })
  const at=s=>page.locator(s)
  const visit=query=>page.goto(origin+'/?'+query)
  const tool=(parent,name='放大')=>at(parent+' .plotWindow').getByRole('button',{name,exact:true})
  const read=(slider,prop='text')=>slider.getAttribute('aria-value'+prop)
  const svg=parent=>at(parent+' svg[data-inspect]')
  const buttons=name=>at('.cmp-result .mpStrip').getByRole('button',{name,exact:true})
  async function download(name){
    const [file]=await Promise.all([page.waitForEvent('download'),buttons(name).tap()])
    return readFile(await file.path(),'utf8')
  }
  const steps={
    async comparison(){
      const [res]=await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname==='/api/comparison'),
        visit('page=comparison&country=USA&peer=CHN&metric=gdp_real_level&cmp_from=2017&cmp_through=2023')])
      const d=await res.json(),chart=svg('.cmp-chart'),action=name=>tool('.cmp-result',name)
      await chart.waitFor()
      const count=calls.length,uri=page.url(),full=await read(chart,'max')
      const from=d.periods[1],to=d.periods.at(-2),dates=d.periods.slice(1,-1)
      await chart.press('Home')
      await chart.press('ArrowRight')
      await action('从此期').press('Enter')
      await chart.press('End')
      await chart.press('ArrowLeft')
      await action('至此期').tap()
      assert.equal(await chart.getAttribute('data-from'),from)
      assert.equal(await chart.getAttribute('data-to'),to)
      assert.equal(await chart.getAttribute('data-period'),to)
      assert.equal(await at('.cmp-inspect input').getAttribute('min'),'1')
      assert.equal(await at('.cmp-inspect input').getAttribute('max'),String(d.periods.length-2))
      const csv=await download('当前图 CSV')
      const [header,...rows]=csv.trimEnd().split(/\r?\n/).map(line=>
        Array.from(line.matchAll(/"((?:[^"]|"")*)"(?:,|$)/g),m=>m[1].replaceAll('""','"')))
      const field=(row,k)=>row[header.indexOf(k)]
      assert.deepEqual(rows.map(r=>[field(r,'economy'),field(r,'period')]),
        d.countries.flatMap(iso=>dates.map(date=>[iso,date])))
      for(const row of rows){
        assert.equal(field(row,'cursor'),to)
        assert.equal(field(row,'visible_from'),from)
        assert.equal(field(row,'visible_to'),to)
      }
      const frozen=await download('HTML')
      const proof=await page.evaluate(text=>{
        const doc=new DOMParser().parseFromString(text,'text/html')
        const chart=doc.querySelector('figure svg')
        return [chart.dataset.from,chart.dataset.to,chart.getAttribute('role'),doc.querySelectorAll('section tbody tr').length]
      },frozen)
      assert.deepEqual(proof,[from,to,'img',d.periods.length*d.countries.length])
      await action('撤销缩放').tap()
      assert.equal(await chart.getAttribute('data-from'),from)
      assert.equal(await read(chart,'max'),full)
      await action('复位').tap()
      assert.equal(await chart.getAttribute('data-from'),null)
      assert.equal(await read(chart,'min'),'0')
      await action('撤销缩放').tap()
      assert.equal(await chart.getAttribute('data-from'),from)
      assert.equal(page.url(),uri)
      assert.equal(calls.length,count,'display zoom must not requery the sample')
    },
    async overview(){
      await page.goto(origin+'/')
      const ticker=at('#ticker-cpi_inflation')
      await ticker.waitFor()
      assert.match(await ticker.innerText(),/涨幅较上年/)
      await ticker.tap()
      const chart=at('.lead .interactivePlot')
      await chart.press('Home')
      await chart.press('ArrowRight')
      const label=await at('.lead .plotWindow time').innerText()
      await tool('.lead','从此期').press('Enter')
      assert.equal(await chart.locator('svg > text').first().textContent(),label)
      // Scroll on the plot itself. Synthetic mouse drags do not exercise native pan-y.
      const state=()=>chart.evaluate(el=>[location.search,el.dataset.from,el.dataset.to,el.dataset.n,
        document.querySelector('.lead .plotWindow time').textContent])
      await chart.evaluate(el=>el.scrollIntoView({block:'center'}))
      const before=await state(),start=await page.evaluate(()=>scrollY)
      const rect=await chart.boundingBox(),x=rect.x+rect.width*.65,y=rect.y+rect.height*.65
      const session=await page.context().newCDPSession(page)
      try{
        for(const d of [0,18,46,75,105]){
          await session.send('Input.dispatchTouchEvent',{type:d?'touchMove':'touchStart',touchPoints:[{x,y:y-d}]})
        }
        await session.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]})
        await page.waitForFunction(n=>scrollY>n,start)
      }finally{await session.detach()}
      assert.deepEqual(await state(),before)
      const source='.leadFoot .seriesTools button:first-child'
      await at(source).tap()
      const details=at('dialog .details')
      await details.waitFor()
      assert.match(await details.innerText(),/FP\.CPI\.TOTL\.ZG/)
      const frozen=await at('.batchSummary [data-state=frozen]').count()
      const notes=await details.innerText()
      if(frozen){
        assert.match(notes,/不会获取新批次/)
        assert.doesNotMatch(notes,/刷新数据/)
      }
      await details.locator('.tabs button').first().tap()
      await details.locator('tbody tr').first().waitFor()
      await page.goBack()
      await at(source+':focus').waitFor()
      assert.equal(await details.count(),0)
      assert.deepEqual(await state(),before)
      if(frozen){
        const [response]=await Promise.all([
          page.waitForResponse(r=>new URL(r.url()).pathname==='/api/overview'&&new URL(r.url()).searchParams.has('refresh')),
          at('.batchTools [aria-label="重读冻结快照"]').tap()
        ])
        const snapshot=await response.json()
        assert.ok(snapshot.frozen&&notes.includes(snapshot.batch_id.slice(0,12)))
        await at('.batchTools [aria-label="重读冻结快照"]').waitFor()
      }
      await page.goBack()
      await at('#ticker-cpi_inflation:focus').waitFor()
    },
    async country(){
      await visit('page=country&country=CHN&metric=gdp_real_growth&range=10Y')
      const chart=at('.cmp-trend .plot')
      const full=Number(await read(chart,'max'))
      await tool('.cmp-trend').tap()
      assert.ok(Number(await read(chart,'max'))<full)
      await chart.press('Home')
      assert.equal(await chart.locator('svg > text').first().textContent(),await at('.cmp-trend .plotWindow time').innerText())
    },
    async pair(){
      await visit('page=research&guide=1&country=CHN&pair=unemployment_rate,cpi_inflation')
      await page.getByRole('button',{name:'确认并分析关系',exact:true}).tap()
      await svg('.pairedTrend').waitFor()
      const summary=await at('.pairFinding').innerText(),count=calls.length
      const options=at('.pairLegend option'),total=await options.count()
      await tool('.pairedTrend').tap()
      assert.ok(await options.count()<total)
      assert.equal(await at('.pairFinding').innerText(),summary)
      assert.equal(calls.length,count)
    },
    async lab(){
      const plan={mode:'time_series',x:'cpi_inflation',y:'health_expenditure_pct_gdp',tx:'level',ty:'level',lag:'0',annual:'',end:'2023-12-31'}
      await visit(new URLSearchParams({page:'research',country:'JPN',opt_study:JSON.stringify(plan),fromPair:'1'}))
      const scatter=svg('.labFit .labPlot')
      await scatter.press('Home')
      assert.equal(await read(scatter),await scatter.locator('circle title').first().textContent())
      await at('#study-lags .statDetails > summary').tap()
      const calendar=svg('#study-lags .labCalendar')
      await calendar.press('ArrowLeft')
      const value=await read(calendar)
      await tool('#study-lags .labCalendar','至此期').tap()
      assert.equal(await calendar.locator('g title').last().textContent(),value)
    },
    async factors(){
      await visit('page=research&guide=1&factors=1&country=USA&start=1992&end=2025')
      const plot=svg('.factorResultsPlot')
      await plot.press('Home')
      await plot.press('ArrowRight')
      await tool('.factorResultsPlot','从此期').tap()
      assert.equal(await at('.factorResultsPlot select').inputValue(),await at('.factorResultsPlot option').first().getAttribute('value'))
      assert.equal(await read(plot,'min'),'1')
    },
    async policy(){
      await visit('page=research&guide=1&policy=clean')
      const plot=svg('.policyTimeline')
      await plot.press('ArrowRight')
      assert.match(await read(plot),/^t = 0 .*%/)
      await tool('.policyTimeline','从此期').tap()
      assert.equal(await plot.locator('.policyReference').count(),0)
      assert.equal(await plot.locator('.policyIntervention').count(),1)
    },
    async briefing(){
      await visit('page=briefing&country=CHN')
      const plot=svg('.brHistory')
      await plot.press('ArrowLeft')
      const year=await at('.brHistory strong').innerText()
      await tool('.brHistory','至此期').tap()
      assert.equal(await at('.brYears button').last().innerText(),year)
    },
    async daily(){
      await visit('daily=1')
      const plot=svg('.featureGraph .dailyChart')
      await plot.tap({position:{x:5,y:12}})
      assert.match(await read(plot),/倒数第 5 .*17 基点/)
      await tool('.featureGraph .dailyChart').tap()
      await plot.press('End')
      assert.match(await read(plot),/倒数第 3 .*8 基点/)
    }
  }
  const names=process.argv.length>3?process.argv.slice(3):Object.keys(steps)
  for(const name of names){
    assert.ok(Object.hasOwn(steps,name),name)
    try{
      await steps[name]()
      assert.deepEqual(errors,[])
      console.log(name,'plot ok')
    }catch(e){console.error(name,e.message,errors);process.exitCode=1}
    errors.length=0
  }
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{await run(browser)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
