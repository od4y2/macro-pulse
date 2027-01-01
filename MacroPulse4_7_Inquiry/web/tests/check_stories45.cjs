// Local browser only. Compare the actual frozen rows, not the separate QA seed.
const assert=require('node:assert/strict')
const {readFile,mkdir,writeFile}=require('node:fs/promises')
const {chromium}=require('playwright-core')
const parseCsv=csv=>require(process.cwd()+'/src/research/localCsv.ts').parseCsv(csv)
const port=Number(process.argv[2])
const folder=process.argv.find(s=>s.startsWith('--out='))?.slice(6)
assert.ok(Number.isInteger(port)&&port>1024)
const origin='http://127.0.0.1:'+port
const g='gdp_real_growth',u='unemployment_rate'
const close=(a,b)=>assert.ok(Math.abs(a-b)<1e-9,a+' differs from '+b)
function pearson(rows){
  const mean=k=>rows.reduce((sum,p)=>sum+p[k],0)/rows.length
  const a=mean(0),b=mean(1)
  let xx=0,yy=0,xy=0
  for(const [x,y] of rows){
    xx+=(x-a)**2
    yy+=(y-b)**2
    xy+=(x-a)*(y-b)
  }
  return xy/Math.sqrt(xx*yy)
}
async function scenario(browser,scenario){
  const desktop=scenario==='growth'
  const report=async meta=>{
    if(folder)await writeFile(folder+'/'+scenario+'.json',JSON.stringify(meta,null,2))
    console.log(JSON.stringify(meta))
  }
  const width=desktop?1440:scenario==='prices'?320:390
  const page=await browser.newPage({serviceWorkers:'block',viewport:{width,height:desktop?900:844},
    reducedMotion:'reduce',colorScheme:desktop?'light':'dark',isMobile:!desktop,hasTouch:!desktop})
  const problems=[],at=selector=>page.locator(selector)
  page.setDefaultTimeout(12000)
  page.on('pageerror',e=>problems.push(e.message))
  if(!desktop)await page.addInitScript(()=>localStorage.setItem('macropulse.locale.v1','en'))
  await page.route('**/*',route=>{
    const r=route.request(),url=new URL(r.url())
    if(url.origin===origin&&r.method()==='GET')return route.continue()
    problems.push([url.pathname,r.method()])
    return route.abort()
  })
  const response=path=>page.waitForResponse(r=>new URL(r.url()).pathname==='/api/'+path)
  const trigger=target=>desktop?target.press('Enter'):target.tap()
  const layout=async()=>{
    const over=await page.evaluate(()=>document.documentElement.scrollWidth-document.documentElement.clientWidth)
    assert.ok(over<2,'page overflow '+over)
  }
  try{
    if(scenario==='history'){
      const tabs=topic=>at('.topicTabs a[href*="story='+topic+'"]')
      await page.goto(origin+'/?story=prices&country=DEU&year=2020&topicEnd=2022')
      await at('.topicBand').first().waitFor()
      // In the switchable study the second view is explicit. Switching tabs
      // and returning must preserve that view as well as its historical base.
      if(await at('.topicMode').count())await trigger(at('.topicMode button').last())
      const seen=async year=>{
        await at('.topicBand[aria-label*="2012 = 100"]').waitFor()
        assert.equal(await at('.topicFinding b').innerText(),String(year))
        assert.equal(new URL(page.url()).searchParams.get('topicEnd'),'2022')
        const q=new URL(await at('#topic-pair').getAttribute('href'),origin).searchParams
        assert.deepEqual([q.get('pairFrom'),q.get('pairTo')],['2013','2022'])
        return at('.topicBand').last().innerText()
      }
      for(const year of [2020,2013]){
        if(year===2013)await trigger(at('.topicBars button').first())
        const before=await seen(year)
        await trigger(tabs('growth'))
        await at('#topic-pair[href*="gdp_real_growth"]').waitFor()
        assert.equal(new URL(page.url()).searchParams.get('topicEnd'),null)
        await trigger(tabs('prices'))
        assert.equal(await seen(year),before)
      }
      await layout()
      assert.deepEqual(problems,[])
      await report({scenario,width,base:2012,years:[2013,2022],selected:[2020,2013],pass:true})
      return
    }
    const topic=scenario==='swap'?'growth':scenario
    const year=topic==='growth'?2020:2023
    // The frozen BIS series for DEU stops in 1998. Use a modern rate window.
    const iso=topic==='rates'?'CHN':'DEU'
    const overview=response('overview')
    await page.goto(origin+'/?story='+topic+'&country='+iso+'&year='+year)
    const data=await (await overview).json()
    const cards=data.economies.find(e=>e.iso===iso).cards
    const input=(metric,yr,month='01')=>cards.find(c=>c.indicator_id===metric).points
      .find(p=>p.period===yr+'-'+month+'-01')?.value
    const open=at('#topic-pair')
    await open.waitFor()
    const query=new URL(await open.getAttribute('href'),origin).searchParams
    assert.equal(query.get('pairRef'),data.batch_id)
    await layout()
    const meta={scenario,iso,width,batch:data.batch_id.slice(0,12),test:await at('.topicCases').innerText()}
    if(topic!=='growth'){
      assert.match(await open.innerText(),/New question/)
      await trigger(at('.topicStudy>details>summary'))
      const rows=await at('.topicAudit tbody tr').evaluateAll(nodes=>nodes.map(n=>[...n.cells].slice(0,-1).map(el=>el.innerText)))
      assert.equal(rows.length,10)
      let index=100
      for(const [y,...values] of rows){
        const t=+y
        if(topic==='rates'){
          const rate='policy_rate_international'
          const a=input(rate,t-1,'12'),b=input(rate,t,'12'),c=input(g,t),d=input(g,t+1)
          assert.equal(values.length,6)
          for(const [i,v] of [a,b,c,d,b-a,d-c].entries())close(+values[i],v)
          assert.equal(query.get('pairMean'),'1')
        }else{
          const cpi=input('cpi_inflation',t)
          index*=1+cpi/100
          close(+values[0],cpi)
          close(+values[1],index)
          assert.equal(query.get('pair'), 'cpi_inflation,unemployment_rate')
        }
      }
      await layout()
      meta.years=[rows[0][0],rows.at(-1)[0]]
      await trigger(at('.topicBars button').first())
      assert.equal(new URL(page.url()).searchParams.get('topicEnd'),String(rows.at(-1)[0]))
      assert.equal(await at('.topicFinding b').innerText(),rows[0][0])
      if(topic==='rates'){
        const country=at('.topicControls .storyCountry select')
        await country.selectOption('DEU')
        await page.waitForFunction(()=>document.querySelector('.topicCases')?.innerText.includes('Comparable 0'))
        assert.equal(new URL(page.url()).searchParams.get('topicEnd'),rows.at(-1)[0])
        assert.equal(await at('.topicFinding b').innerText(),rows[0][0])
        await country.selectOption(iso)
        await page.waitForFunction(()=>document.querySelector('.topicCases')?.innerText.includes('Comparable 10'))
        assert.equal(await at('.topicFinding b').innerText(),rows[0][0])
        meta.switched='CHN → DEU (no 2015–24 data) → CHN'
        await trigger(open)
        await at('.pairPlan').waitFor()
        assert.ok(await at('.pairPlan input[type=checkbox]').isChecked())
      }
    }else{
      assert.equal(query.get('pairChanges'),'y')
      assert.equal(query.get('pairFrom'),'2016')
      assert.equal(query.get('pairTo'),'2025')
      if(desktop){
        const damaged=new URL(await open.getAttribute('href'),origin)
        damaged.searchParams.delete('pairChanges')
        const broken=await browser.newPage({serviceWorkers:'block'})
        await broken.route('**/*',r=>new URL(r.request().url()).origin===origin?r.continue():r.abort())
        await broken.goto(damaged.href)
        const issue=await broken.locator('.pairPlan [role=alert]').innerText({timeout:6000})
        assert.match(issue,/变换不完整/)
        assert.ok(await broken.locator('.pairPlan>form .labPrimary').isDisabled())
        meta.rejected=issue
        await broken.close()
      }
      await open.scrollIntoViewIfNeeded()
      await open.focus()
      const top=await page.evaluate(()=>window.scrollY)
      await trigger(open)
      const axis=which=>at('.pairAxis.'+which+' button[aria-pressed]')
      await axis('y').waitFor()
      assert.equal(await axis('y').getAttribute('aria-pressed'),'true')
      if(!desktop)await trigger(at('.pairPlan>form>.labActions button').nth(1))
      assert.equal(await axis('x').getAttribute('aria-pressed'),String(!desktop))
      assert.equal(await axis('y').getAttribute('aria-pressed'),String(desktop))
      const compare=async target=>{
        const pending=response('research')
        await trigger(target)
        const study=await (await pending).json()
        await at('.pairFinding').waitFor()
        const pair=study.points.map(p=>[p.x_value,p.y_value])
        close(pearson(pair),study.fit.pearson_r)
        assert.equal(await at('.pairFinding strong').last().innerText(),pearson(pair).toFixed(3))
        return study
      }
      const result=await compare(at('.pairPlan>form .labPrimary'))
      const req=result.request
      assert.deepEqual([req.x_indicator,req.y_indicator,req.x_transform,req.y_transform,req.lag_steps],
        desktop?[g,u,'level','pp_change',0]:[u,g,'pp_change','level',0])
      assert.equal(new URL(page.url()).searchParams.get('pairChanges'),desktop?'y':'x')
      const rows=[]
      assert.equal(result.points.length,10)
      for(const [i,p] of result.points.entries()){
        const t=2016+i,a=input(g,t),b=input(u,t-1),c=input(u,t)
        assert.equal(p.x_period,t+'-01-01')
        assert.equal(p.y_period,p.x_period)
        close(desktop?p.x_value:p.y_value,a)
        close(desktop?p.y_value:p.x_value,c-b)
        rows.push([t,a,b,c,c-b])
      }
      meta.sample=result.sampleId
      meta.r=result.fit.pearson_r
      meta.heading=await at('#pair-result').innerText()
      await trigger(at('.pairReading .growthInputs summary'))
      await layout()
      if(desktop){
        const download=page.waitForEvent('download')
        await trigger(at('.pairReading .growthInputs button'))
        const file=await download
        if(folder)await file.saveAs(folder+'/change-'+file.suggestedFilename())
        const {head,body}=parseCsv(await readFile(await file.path(),'utf8'))
        assert.equal(body.length,10)
        for(const [i,line] of body.entries()){
          rows[i].forEach((value,j)=>close(+line[j],value))
          assert.equal(line[head.indexOf('local_batch')],data.batch_id)
          assert.equal(line[head.indexOf('sample_id')],result.sampleId)
          assert.equal(line[head.indexOf('y')],'unemployment_delta_pp')
        }
        meta.csv=file.suggestedFilename()
        meta.rows=rows
        for(const swap of [true,false]){
          await trigger(at('.pairPlan>form>.labActions button').nth(1))
          await trigger(at('.pairPlan>form .labPrimary'))
          const audit=at('.pairReading .growthInputs')
          await trigger(audit.locator('summary'))
          const file=page.waitForEvent('download')
          await trigger(audit.locator('button'))
          const item=await file
          if(folder)await item.saveAs(folder+'/'+(swap?'swapped-':'restored-')+item.suggestedFilename())
          const {body,head}=parseCsv(await readFile(await item.path(),'utf8'))
          const id=body[0][head.indexOf('sample_id')]
          assert.equal(body.length,10)
          assert.equal(id===result.sampleId,!swap)
          assert.ok(body.every(r=>r[head.indexOf('sample_id')]===id&&r[head.indexOf(swap?'x':'y')]==='unemployment_delta_pp'))
          body.forEach((r,i)=>rows[i].forEach((value,j)=>close(+r[j],value)))
          meta[swap?'swapped':'restored']=id
        }
        const levels=await compare(at('.pairExplore [role=group] button').first())
        assert.equal(levels.request.y_transform,'level')
        close(pearson(rows.map(r=>[r[1],r[3]])),levels.fit.pearson_r)
        meta.level=levels.fit.pearson_r
        await page.goBack()
        await at('#topic-pair').waitFor()
        await page.waitForFunction(()=>document.activeElement?.id==='topic-pair')
        assert.equal(await at('.topicFinding b').innerText(),String(year))
        const delta=await page.evaluate(t=>Math.abs(scrollY-t),top)
        assert.ok(delta<=4,'scroll changed by '+delta)
        meta.returnDelta=delta
      }else{
        const next=at('.pairContinue a')
        const plan=JSON.parse(new URL(await next.getAttribute('href'),origin).searchParams.get('opt_study'))
        assert.deepEqual([plan.tx,plan.ty],['pp_change','level'])
        const pending=response('research')
        await trigger(next)
        const deep=await (await pending).json()
        assert.equal(deep.sampleId,result.sampleId)
        await at('.studyResult .growthInputs').waitFor()
        await layout()
        meta.deep=deep.sampleId
      }
    }
    assert.deepEqual(problems,[])
    await report({...meta,pass:true})
  }catch(err){
    await report({scenario,width,pass:false,errors:problems,reason:err.stack})
    console.error(scenario,problems,await at('[role=alert]').allTextContents(),
      await at('body').innerText().then(s=>s.slice(0,700)),err)
    process.exitCode=1
  }finally{await page.close()}
}
;(async()=>{
  if(folder)await mkdir(folder,{recursive:true})
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{for(const name of process.argv.length>3?process.argv.slice(3).filter(s=>!s.startsWith('--out=')):['growth','swap','rates','prices'])await scenario(browser,name)}
  finally{await browser.close()}
})()
