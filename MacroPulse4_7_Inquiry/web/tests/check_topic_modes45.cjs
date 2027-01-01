// A temporary local Chrome profile. All figures are read from the same pinned snapshot.
const assert=require('node:assert/strict')
const {readFile,writeFile,mkdir}=require('node:fs/promises')
const {chromium}=require('playwright-core')
const parseCsv=csv=>require(process.cwd()+'/src/research/localCsv.ts').parseCsv(csv)
const [port,run,folder,...cases]=process.argv.slice(2)
assert.ok(/^\d+$/.test(port)&&+port>1024&&+port<=65535)
assert.ok(/^[a-z0-9-]+$/.test(run))
assert.ok(cases.length&&cases.every(s=>['prices','growth','rates'].includes(s)))
const old=run==='before',origin='http://127.0.0.1:'+port
const close=(a,b)=>assert.ok(Number.isFinite(a)&&Math.abs(a-b)<1e-9,a+' vs '+b)
const g='gdp_real_growth',u='unemployment_rate',rate='policy_rate_international'
function correlation(rows){
  const mean=i=>rows.reduce((s,r)=>s+r[i],0)/rows.length
  const mx=mean(0),my=mean(1)
  const product=(i,j)=>rows.reduce((s,r)=>s+(r[i]-mx)*(r[j]-my),0)
  return product(0,1)/Math.sqrt(product(0,0)*product(1,1))
}
async function test(browser,topic){
  const prices=topic==='prices',growth=topic==='growth'
  const resumePrice=prices&&run.startsWith('resume')
  const width=growth?1440:prices?320:390
  const context=await browser.newContext({serviceWorkers:'block',locale:growth?'en-US':'zh-CN',
    viewport:{width,height:growth?900:prices?680:844},reducedMotion:'reduce',isMobile:!growth,hasTouch:!growth,
    colorScheme:prices?'dark':'light'})
  const page=await context.newPage(),errors=[],calls=[]
  await page.addInitScript(()=>Object.defineProperty(navigator,'clipboard',{value:{
    writeText:async text=>window.testCopy=text,readText:async()=>window.testCopy}}))
  if(growth)await page.addInitScript(()=>localStorage.setItem('macropulse.locale.v1','en'))
  page.setDefaultTimeout(8000)
  page.on('pageerror',e=>errors.push(e.message))
  const snapshots=[]
  page.on('response',r=>{
    const {pathname}=new URL(r.url())
    if(r.status()>=400)errors.push([pathname,r.status()])
    if(pathname==='/api/overview')snapshots.push(r.json().catch(()=>null))
  })
  await page.route('**/*',r=>{
    const req=r.request(),url=new URL(req.url())
    if(url.origin!==origin||req.method()!=='GET'){errors.push(url.pathname);return r.abort()}
    if(url.pathname.startsWith('/api/'))calls.push(url.pathname)
    return r.continue()
  })
  const at=s=>page.locator(s)
  const enter=async target=>growth?target.press('Enter'):target.tap()
  const source=at('#topic-pair'),controls=at('.topicControls>select')
  const tab=t=>enter(at('.topicTabs a[href*="story='+t+'"]'))
  const mode=i=>at('.topicMode button').nth(i)
  const params=()=>new URL(page.url()).searchParams
  const pair=async()=>new URL(await source.getAttribute('href'),origin).searchParams
  const year=async()=>Number(await at('.topicFinding b').innerText())
  async function screen(tag){
    await page.evaluate(()=>document.fonts.ready)
    await page.evaluate(()=>scrollTo(0,0))
    if(tag&&!growth)await page.waitForTimeout(200) // let Chrome clear transient touch feedback
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    const path=folder+'/topics-'+topic+'-'+width+'-'+run+tag
    await page.screenshot({path:path+'.png',animations:'disabled'})
    if(!tag)await page.screenshot({path:path+'-full.png',animations:'disabled',fullPage:true})
    result[tag||'start']={path:path.split('/').at(-1),url:new URL(page.url()).search,axis:await at('.topicStudy').innerText(),
      frame:await page.evaluate(()=>[innerWidth,innerHeight,devicePixelRatio,document.documentElement.lang,document.documentElement.dataset.theme])}
  }
  let counter=0
  const filename=async button=>{
    const pending=page.waitForEvent('download')
    await enter(button)
    const item=await pending
    const file=topic+'-'+(++counter)+'-'+item.suggestedFilename()
    await item.saveAs(folder+'/'+file)
    result.downloads.push(file)
    return parseCsv(await readFile(folder+'/'+file,'utf8'))
  }
  const download=async holder=>{
    const section=at(holder)
    if(!await section.evaluate(e=>e.open))await enter(section.locator('summary'))
    const {head,body}=await filename(section.locator('button').first())
    assert.equal(body.length,10)
    const rows=body.map(row=>Object.fromEntries(head.map((k,i)=>[k,row[i]])))
    assert.ok(rows.every(r=>r.local_batch===data.batch_id))
    return rows
  }
  const result={run,topic,width,downloads:[],chrome:browser.version(),calls,errors}
  let data
  try{
    const iso=prices||growth?'DEU':'CHN'
    await page.goto(origin+'/'+(prices?'?story=prices&country=DEU&year=2020&topicEnd=2022':'?story=jobs&country='+iso))
    if(!prices){
      await tab(topic)
      await source.waitFor()
      await controls.selectOption({label:growth?'2020':'2023'})
    }
    await source.waitFor()
    assert.equal(await year(),growth||prices?2020:2023)
    await screen('')
    data=await snapshots.at(-1)
    result.batch=data.batch_id.slice(0,12)
    assert.equal(result.batch,'c30d501ea409')
    const cards=data.economies.find(e=>e.iso===iso).cards
    const input=(metric,year,m='01')=>cards.find(c=>c.indicator_id===metric).points.find(p=>p.period===year+'-'+m+'-01')?.value
    if(old){
      await enter(mode(1))
      await screen('-alternate')
      await enter(mode(0))
      await screen('-restore')
    }else{
      const startCalls=calls.length
      const initial=await at('.topicFinding').innerText()
      const selected=await year()
      const position=await mode(1).boundingBox()
      if(growth){
        assert.match(await at('.topicFit[aria-live]').innerText(),/-0\.838/)
        assert.equal((await pair()).get('pairChanges'),'y')
        assert.equal(await at('.topicScatter button').count(),10)
      }
      await enter(mode(1))
      assert.equal(await mode(1).getAttribute('aria-pressed'),'true')
      assert.equal(await year(),selected)
      assert.equal(params().get('topicMode'),'1')
      await screen('-alternate')
      assert.equal(calls.length,startCalls)
      if(!resumePrice){
        const years=at('.topicDates button')
        result.accessibility=await at('.topicDates').ariaSnapshot()
        assert.equal(await years.count(),10)
        assert.equal((await at('.topicDates button[aria-pressed=true]').getAttribute('aria-label')).startsWith(String(selected)),true)
        assert.equal(await at('.studySave').count(),1)
        if(!growth)assert.equal(await at('.topicBand button[aria-pressed=true]').count(),2)
        // The browser profile is isolated and carries no user's clipboard.
        await enter(at('.topicControls>button').last())
        const url=await page.evaluate(()=>navigator.clipboard.readText())
        assert.equal(url,page.url())
        result.copied=new URL(url).search
        const fresh=await browser.newContext({serviceWorkers:'block'})
        const replay=await fresh.newPage()
        await replay.route('**/*',route=>new URL(route.request().url()).origin===origin?route.continue():route.abort())
        await replay.goto(url)
        assert.equal(await replay.locator('.topicFinding b').innerText(),String(selected))
        assert.equal(await replay.locator('.topicMode button').last().getAttribute('aria-pressed'),'true')
        assert.equal(await replay.locator('.topicDates button').last().innerText().then(s=>s.slice(0,4)),params().get('topicEnd'))
        await fresh.close()
        if(growth){
          const movement=Math.abs(position.y-(await mode(1).boundingBox()).y)
          assert.ok(movement<=2,'Mode controls shifted by '+movement)
          result.shift=movement
          const point=at('.topicScatter button[aria-pressed=true]')
          await point.press('ArrowRight')
          assert.equal(await year(),2021)
          assert.equal(await point.evaluate(n=>n===document.activeElement),true)
          await point.press('Home')
          assert.equal(await year(),2016)
          await point.press('End')
          assert.equal(await year(),2025)
        }else if(prices){
          await at('.topicBand button[aria-pressed=true]').last().press('ArrowRight')
          assert.equal(await year(),2021)
          assert.equal(params().get('topicEnd'),'2022')
        }else{
          await enter(at('.topicBand').last().locator('button').last())
          assert.equal(await year(),2024)
          assert.match(await at('.topicFinding').innerText(),/2025–2026.*无法比较/)
          await screen('-missing')
        }
        await controls.selectOption({label:String(selected)})
        await page.evaluate(()=>scrollTo(0,0))
      }
      await enter(at('.topicControls>button').first())
      await at('.topicStudy>details[open] summary:focus').waitFor()
      result.verify=await at('.topicStudy>details summary').boundingBox()
      assert(result.verify.y>0&&result.verify.y+result.verify.height<result.start.frame[1])
      const rows=resumePrice?null:await download('.topicStudy>details')
      if(!resumePrice)assert.ok(rows.every(r=>+r.selected===selected))
      let top
      const toLab=async()=>{
        await source.scrollIntoViewIfNeeded()
        await source.focus()
        top=await page.evaluate(()=>scrollY)
        await enter(source)
      }
      const returnHome=async()=>{
        await page.goBack()
        await page.waitForFunction(()=>document.activeElement?.id==='topic-pair')
        result.scrollDelta=await page.evaluate(y=>Math.abs(y-scrollY),top)
        assert.ok(result.scrollDelta<=4,'scroll delta = '+result.scrollDelta)
        assert.equal(await year(),selected)
        assert.equal(await mode(1).getAttribute('aria-pressed'),'true')
      }
      if(prices){
        if(!resumePrice){
        let index=100
        assert.equal(+rows[0].year,2013)
        for(const r of rows){
          index*=1+input('cpi_inflation',r.year)/100
          close(+r.index_2012_100,index)
          close(+r.cumulative_pct,index-100)
          assert.equal(r.y,'index_2012_100')
        }
        assert.match(await at('.topicBand').last().innerText(),/2012.*100/)
        assert.match(initial,/1\.45%.*0\.14%/)
        result.index2020=rows[7].index_2012_100
        }
        await tab('growth')
        await at('#topic-pair[href*="gdp_real_growth"]').waitFor()
        assert.equal(params().get('topicMode'),null)
        await tab('prices')
        await at('#topic-pair[href*="cpi_inflation"]').waitFor()
        assert.equal(params().get('topicEnd'),'2022')
        assert.equal(params().get('topicMode'),'1')
        const route=await pair()
        assert.deepEqual([route.get('pairFrom'),route.get('pairTo')],['2013','2022'])
        await toLab()
        await at('.pairPlan').waitFor()
        await returnHome()
      }else if(growth){
        const route=await pair()
        assert.deepEqual([route.get('pairFrom'),route.get('pairTo'),route.get('pairChanges')],['2016','2025',null])
        const levels=[],changes=[]
        for(const [i,r] of rows.entries()){
          const y=2016+i,x=input(g,y),v=input(u,y)
          close(+r.year,y);close(+r.growth_pct,x);close(+r.unemployment_pct,v)
          assert.equal(r.y,'unemployment_pct')
          levels.push([x,v]);changes.push([x,v-input(u,y-1)])
        }
        assert.equal(correlation(changes).toFixed(3),'-0.838')
        assert.equal(correlation(levels).toFixed(3),'0.015')
        assert.match(await at('.topicFit[aria-live]').innerText(),/0\.015/)
        await toLab()
        const form=at('.pairPlan>form')
        result.correlations=[correlation(changes),correlation(levels)]
        assert.match(result['-alternate'].axis,/Direction changed.*Δr 0.85/)
        result.ids=[]
        const studies=[]
        page.on('response',res=>{
          if(new URL(res.url()).pathname==='/api/research')studies.push(res.json())
        })
        for(const phase of [0,1,2]){
          const swap=phase===1
          if(phase)await enter(form.locator('.labActions button').nth(1))
          await enter(form.locator('.labPrimary'))
          await at('.pairReading .growthInputs summary').waitFor()
          const a=swap?u:g,b=swap?g:u
          const resultLab=(await Promise.all(studies)).find(res=>res.request.x_indicator===a)
          const r=resultLab.request
          assert.deepEqual([r.x_indicator,r.y_indicator,r.x_transform,r.y_transform],[a,b,'level','level'])
          assert.deepEqual(resultLab.points.map(p=>swap?[p.y_value,p.x_value]:[p.x_value,p.y_value]),levels)
          result.ids.push(resultLab.sampleId)
          const deep=await download('.pairReading .growthInputs')
          assert.ok(deep.every(p=>p.sample_id===resultLab.sampleId&&
            p.x===(swap?'unemployment_pct':'growth_pct')&&p.y===(swap?'growth_pct':'unemployment_pct')))
          assert.equal(await at('.pairReading .studySave').count(),1)
        }
        assert.notEqual(result.ids[0],result.ids[1])
        assert.equal(result.ids[0],result.ids[2])
        await enter(at('.pairContinue a'))
        await at('.studyResult .growthInputs').waitFor()
        const final=await download('.studyResult .growthInputs')
        assert.ok(final.every(r=>r.sample_id===result.ids[0]&&r.y==='unemployment_pct'))
        await page.goBack()
        await at('.pairPlan').waitFor()
        await returnHome()
      }else{
        let n=0
        for(const r of rows){
          const t=+r.year
          assert.equal(+r.lag_years,2)
          close(+r.dec_delta_pp,input(rate,t,'12')-input(rate,t-1,'12'))
          if(input(g,t+2)==null){
            assert.equal(r.status,'missing')
            assert.equal(r.growth_t2_delta_pp,'')
          }else{
            close(+r.growth_t2_delta_pp,input(g,t+2)-input(g,t+1))
            n++
          }
        }
        result.count=n
        assert.match(await at('.topicCases').innerText(),/未到期.*2026/)
        assert.match(await at('.topicSensitivity').innerText(),/方向改变/)
        assert.equal(n,9)
        assert.match(await at('.topicCases').innerText(),/可比 9/)
        assert.match(await at('.topicFinding').innerText(),/GDP 2024–2025/)
        await toLab()
        await at('.pairPlan').waitFor()
        await returnHome()
        const place=at('.topicControls select').first()
        await place.selectOption('DEU')
        await page.waitForFunction(()=>document.querySelector('.topicCases')?.innerText.includes('可比 0'))
        await screen('-no-pairs')
        await place.selectOption('CHN')
        await page.waitForFunction(()=>document.querySelector('.topicCases')?.innerText.includes('可比 9'))
        assert.equal(await year(),selected)
      }
      await enter(mode(0))
      assert.equal(await at('.topicFinding').innerText(),initial)
      assert.equal(params().get('topicMode'),null)
      assert.equal(await year(),selected)
      await screen('-restore')
      if(growth){
        const changes=await download('.topicStudy>details')
        assert.ok(changes.every(r=>r.y==='unemployment_delta_pp'))
        close(+changes[0].prior_unemployment_pct,input(u,2015))
      }else if(prices){
        const raw=await download('.topicStudy>details')
        assert.ok(raw.every(r=>r.y==='cpi_pct'))
      }else{
        const one=await download('.topicStudy>details')
        assert.equal(one.length,10)
        one.forEach(r=>{
          const t=+r.year
          close(+r.growth_t1_delta_pp,input(g,t+1)-input(g,t))
          assert.equal(+r.observation_year,t+1)
          assert.ok(+r.dec_delta_pp<=0)
        })
        assert.match(await at('.topicCases').innerText(),/没有可判断的加息样本/)
        const examples=await at('.crossExample').allInnerTexts()
        result.foreign=examples
        assert.deepEqual(examples,['核对英国 2023','核对韩国 2023'])
        await enter(at('.crossExample').first())
        assert.equal(params().get('country'),'GBR')
        assert.equal(await year(),2023)
        assert.match(await at('.topicFinding').innerText(),/上升 1\.75 .*2024 .*上升/)
        await screen('-uk')
        await enter(at('.returnExample'))
        assert.equal(params().get('country'),'CHN')
        assert.equal(await year(),2023)
      }
      const hit=at('.topicCases button[aria-pressed=false]').first()
      const hitYear=await hit.innerText()
      await enter(hit)
      assert.equal(await year(),+hitYear)
      await screen('-exception')
      await enter(mode(1))
      await enter(at('.topicLatest'))
      assert.equal(params().get('topicMode'),'1')
      assert.equal(params().get('topicEnd'),null)
      result.latest=await year()
      if(prices||growth){
        await page.goto(origin+'/?story='+topic+'&country=DEU&year=1909&topicEnd=1909')
        await source.waitFor()
        assert.equal(await year(),1909)
        assert.match(await at('.topicCases').innerText(),/可比 0|Comparable 0/)
        assert.equal(await at('.topicScatter svg').count(),0)
        assert.equal(await at('.topicFit b').count(),growth?1:0)
        if(growth)assert.equal(await at('.topicFit b').innerText(),'r = —')
        await screen('-no-pairs')
      }
    }
    assert.deepEqual(errors,[])
    result.passed=true
    console.log(JSON.stringify({run,topic,calls,passed:true}))
  }catch(e){
    result.failure=e.stack
    await page.screenshot({path:folder+'/'+topic+'-failure.png'})
    console.error(topic,errors,calls,page.url(),(await at('body').innerText()).slice(0,280))
    throw e
  }finally{await writeFile(folder+'/'+topic+'.json',JSON.stringify(result,null,2));await context.close()}
}
;(async()=>{
  await mkdir(folder,{recursive:true})
  const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{for(const t of cases){try{await test(b,t)}catch(e){console.error(e);process.exitCode=1}}}finally{await b.close()}
})()
