// Verify the displayed coefficients against the actual local research response.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const {readFileSync}=require('node:fs')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<=65535)
const origin='http://127.0.0.1:'+port
const screenshots=process.argv[3]
const plan={mode:'time_series',x:'unemployment_rate',y:'cpi_inflation',tx:'level',ty:'level',lag:'0',annual:''}

function correlation(rows){
  const mean=k=>rows.reduce((sum,p)=>sum+p[k],0)/rows.length
  const mx=mean('x_value'),my=mean('y_value')
  const X=rows.map(p=>p.x_value-mx),Y=rows.map(p=>p.y_value-my)
  const dot=(x,y)=>x.reduce((sum,v,i)=>sum+v*y[i],0)
  return dot(X,Y)/Math.sqrt(dot(X,X)*dot(Y,Y))
}

async function check(browser,width,lang,theme,options={},name='base'){
  const ctx=await browser.newContext({viewport:{width,height:width===320?680:950},hasTouch:width<600,serviceWorkers:'block',
    storageState:{cookies:[],origins:[{origin,localStorage:[
      {name:'macropulse.locale.v1',value:lang},{name:'macropulse.theme.v1',value:theme}
    ]}]}})
  ctx.setDefaultTimeout(18000)
  const errors=[]
  ctx.on('weberror',err=>errors.push(err.error().message))
  await ctx.route('**/*',route=>route.request().method()==='GET'&&new URL(route.request().url()).origin===origin?route.continue():route.abort())
  const p=await ctx.newPage()
  try{
    const params=new URLSearchParams({page:'research',country:'CHN',opt_study:JSON.stringify({...plan,...options})})
    const response=p.waitForResponse(res=>new URL(res.url()).pathname==='/api/research')
    await p.goto(origin+'/?'+params)
    const study=await (await response).json()
    const fit=p.locator('.labFit'),panel=fit.locator('.pairedInsights')
    await panel.waitFor()
    await p.evaluate(()=>document.fonts.ready)
    const rows=panel.locator('.pairEstimate')
    const pts=study.points
    assert.equal(await fit.locator('code').innerText(),study.sampleId)
    assert.equal(await rows.first().locator('strong').innerText(),'r = '+correlation(pts).toFixed(3))
    const marks=await fit.locator('svg .pairHighlight').count()
    assert.ok(marks===1||marks===3)
    assert.doesNotMatch(await panel.innerText(),/协方差|covariance|undefined|NaN/)
    if(name==='base'){
      const heading=panel.locator('h4')
      const title=await heading.innerText()
      assert.match(title,lang==='zh'?/失业率.*CPI 涨幅/:/Unemployment.*CPI inflation/)
      const cutoff=Number(pts[0].y_period.slice(0,4))+5
      const later=pts.filter(pt=>Number(pt.y_period.slice(0,4))>=cutoff)
      assert.equal(await rows.count(),2)
      const estimates=panel.locator('.pairEstimates')
      const plot=panel.locator('.labPlot')
      const numbers=await estimates.boundingBox(),chart=await plot.boundingBox()
      if(width<=600){
        assert.ok(numbers.y+numbers.height<=chart.y,'Read both samples before the plot on a phone')
        const button=await estimates.locator('button').boundingBox()
        const bar=await p.locator('.phoneBar').boundingBox()
        assert.ok(button.y+button.height<=bar.y,'Recheck must be above bottom navigation')
      }else{
        assert.ok(numbers.x>=chart.x+chart.width,'Compare samples beside the plot on desktop')
      }
      assert.equal(await rows.last().locator('strong').innerText(),'r = '+correlation(later).toFixed(3))
      assert.ok((await rows.last().innerText()).includes(later[0].y_period.slice(0,4)))
      if(study.sampleId==='c78bbb550499fe599fcccb7254688a453ae22fd427605a202f8c688900555746'){
        assert.match(title,lang==='zh'?/只看 1996–2025 年.*几乎没有线性关系/:/little linear correlation in 1996–2025/)
        const lead=await panel.locator('.pairTakeaway').innerText()
        assert.match(lead,lang==='zh'?/1991–2025.*-0\.500.*0\.018/:/-0\.500 in 1991–2025.*0\.018 in 1996–2025/)
        if(lang==='zh')assert.match(lead,/失业率较高时，CPI 涨幅往往较低/)
        if(width===1470)assert.ok(await heading.evaluate(el=>el.clientHeight<=parseFloat(getComputedStyle(el).lineHeight)+1),'Keep the desktop finding on one line')
        assert.equal(marks,3)
        assert.match(await panel.innerText(),/1993–1995/)
        for(const value of ['2.69%','3.00%','14.61%','24.26%','4.09%','3.57%','-0.500','0.018'])
          assert.ok((await panel.innerText()).includes(value),value)
        const baseline=await plot.locator('line[stroke="#ffb873"]').getAttribute('y1')
        const toggle=panel.locator(':scope > details > summary')
        await toggle.click()
        await panel.locator('.insightBody summary').click()
        for(const [view,n,r] of [['marked',32,'-0.209'],['later',30,'0.018'],['all',35,'-0.500']]){
          const choice=panel.locator('[data-check='+view+']')
          await choice.click()
          assert.equal(await choice.getAttribute('aria-pressed'),'true')
          const current=await heading.innerText()
          if(view==='marked'){
            assert.match(current,lang==='zh'?/去掉标记点后.*弱负相关/:/weak negative correlation without the marked pairs/)
            assert.doesNotMatch(current,/1996/)
          }else if(view==='later'){
            assert.match(current,lang==='zh'?/1996–2025 年.*几乎没有线性关系/:/little linear correlation in 1996–2025/)
            assert.doesNotMatch(current,/正相关|positive correlation/)
          }else assert.equal(current,title)
          assert.equal(await plot.locator('circle').count(),n)
          assert.equal(await plot.locator('.pairHighlight').count(),view==='all'?3:0)
          assert.ok((await choice.innerText()).includes(r))
          assert.equal(await fit.locator('code').innerText(),study.sampleId)
          const evidence=panel.locator('.pairEvidence[data-sample='+view+']')
          const text=await evidence.innerText()
          assert.ok(text.includes('n = '+n+' · r = '+r))
          const sample=pts.filter(p=>view==='all'||(view==='later'?+p.y_period.slice(0,4)>=1996:
            ![1993,1994,1995].includes(+p.y_period.slice(0,4))))
          for(const key of ['x_value','y_value']){
            const mean=sample.reduce((sum,p)=>sum+p[key],0)/sample.length
            assert.ok(text.includes(mean.toFixed(2)+'%'))
          }
          const exact=await panel.locator('.insightBody details').innerText()
          assert.ok(exact.includes('n = '+n)&&exact.includes(study.sampleId))
          if(view==='later'){
            assert.match(text,/接近零|close to zero/)
            assert.doesNotMatch(text,/有 [0-9]+ 组|In [0-9]+ of/)
            assert.doesNotMatch(exact,/1999-01-01/)
            assert.equal(await panel.locator('.pairExample').count(),0)
          }else{
            const count=view==='marked'?13:10
            assert.ok(text.includes(lang==='zh'?'在 '+n+' 组配对中，有 '+count+' 组':'In '+count+' of '+n+' pairs'))
            assert.ok(exact.includes('1999-01-01'))
            assert.ok((await panel.locator('.pairExample').innerText()).includes(view==='marked'?'1992':'1993–1995'))
          }
          assert.equal(await panel.locator('.pairBaseline').count(),view==='all'?0:1)
          if(view!=='all'){
            assert.match(await panel.locator('.pairBaseline').innerText(),/n = 35 · r = -0.500/)
            assert.notEqual(await plot.locator('line[stroke="#ffb873"]').getAttribute('y1'),baseline)
            assert.ok((await panel.locator('.pairTakeaway').innerText()).includes(r))
          }
        }
        await panel.locator('.insightBody summary').click()
        await toggle.click()
      }
    }else if(name==='lag'){
      assert.match(await panel.locator('h4').innerText(),/前一年.*年度变化/)
      assert.match(await panel.locator('.pairExample').innerText(),/个百分点/)
    }else if(name==='cross'){
      assert.match(await rows.last().innerText(),/Without/)
      const coefficients=pts.map(pt=>correlation(pts.filter(x=>x!==pt)))
      const extreme=coefficients.sort((a,b)=>Math.abs(b-study.fit.pearson_r)-Math.abs(a-study.fit.pearson_r))[0]
      assert.equal(await rows.last().locator('strong').innerText(),'r = '+extreme.toFixed(3))
      await panel.locator('.omitRows summary').click()
      const table=panel.locator('.omitRows tbody tr')
      assert.equal(await table.count(),pts.length+1)
      for(const coefficient of coefficients){
        assert.ok((await panel.locator('.omitRows table').innerText()).includes(coefficient.toFixed(3)))
      }
      if(pts.length===10&&extreme.toFixed(3)==='0.625'){
        assert.match(await panel.locator('.pairTakeaway').innerText(),/Mexico.*0\.622/)
        assert.equal(await panel.locator('.maxShift').count(),2)
      }
    }
    const label=[name,width,lang,theme].join('-')
    console.log(label,study.sampleId.slice(0,10),(await panel.innerText()).replace(/\s+/g,' ').slice(0,270))
    const fits=async()=>assert.equal(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&
      el.getBoundingClientRect().right<=innerWidth+1&&document.documentElement.scrollWidth<=innerWidth+1),true)
    await fits()
    if(screenshots)await panel.screenshot({path:screenshots+'/insight-'+label+'.png',animations:'disabled'})
    await panel.locator(':scope > details > summary').press('Enter')
    await panel.locator('.insightBody').waitFor()
    await fits()
    await panel.locator('.insightBody summary').press('Enter')
    await fits()
    assert.ok((await panel.innerText()).includes(study.sampleId))
    if(study.sampleId==='c78bbb550499fe599fcccb7254688a453ae22fd427605a202f8c688900555746'){
      // Check the original observations, independently of the adjacent-year changes.
      assert.match(await panel.locator('.insightBody .insightRate').nth(1).innerText(),/1994[\s\S]*2\.90%[\s\S]*24\.26%/)
      assert.match(await panel.locator('.insightBody').innerText(),/1999-01-01/)
      if(width===1470){
        const manifest=JSON.parse(study.downloads['manifest.json'])
        const html=p.locator('#study-save button').filter({hasText:'HTML'})
        const primary=p.locator('.studyJumps .getReport')
        const check=view=>panel.locator('[data-check='+view+']').click()
        const review=origin+'/api/review?report='
        await check('marked')
        const downloads=[]
        p.on('download',file=>downloads.push(file.suggestedFilename()))
        let release
        const held=new Promise(resolve=>{release=resolve})
        await p.route(review+'1',async route=>{await held;await route.abort()},{times:1})
        const [stale]=await Promise.all([p.waitForRequest(review+'1'),html.click()])
        assert.equal(stale.headers()['x-macropulse-view'],'marked')
        assert.equal(await primary.isDisabled(),true)
        await check('later')
        assert.equal(await primary.isEnabled(),true)
        release()
        assert.deepEqual(downloads,[])
        await p.route(review+'*',route=>route.continue())
        for(const [mode,format,button] of [['later','pdf',primary],['marked','html',html]]){
          await check(mode)
          const [file,response]=await Promise.all([
            p.waitForEvent('download',{timeout:47000}),
            p.waitForResponse(r=>r.url().startsWith(review),{timeout:47000}),
            button.click(),
          ])
          assert.equal(response.status(),200)
          assert.equal(response.request().headers()['x-macropulse-view'],mode)
          assert.equal(file.suggestedFilename(),'MacroPulse-'+manifest.research_run_id.slice(0,12)+'-'+mode+'.'+format)
          const bytes=readFileSync(await file.path())
          if(format==='pdf'){
            assert.equal(response.headers()['x-macropulse-view'],mode)
            assert.equal(response.headers()['x-macropulse-sample'],study.sampleId)
            assert.equal(bytes.subarray(0,5).toString(),'%PDF-')
          }else{
            const offline=await browser.newContext({offline:true,javaScriptEnabled:false,viewport:{width:320,height:800}})
            const doc=await offline.newPage()
            await doc.setContent(bytes.toString())
            const text=await doc.locator('main').innerText()
            for(const detail of [study.sampleId,manifest.research_run_id,'1993、1994、1995','-0.500','-0.209','0.018','不能证明稳健性'])
              assert.ok(text.includes(detail),detail)
            assert.equal(await doc.locator('figure').first().locator('circle').count(),32)
            assert.equal(await doc.locator('figure').nth(1).locator('circle').count(),35)
            assert.equal(await doc.locator('ellipse').count(),3)
            assert.equal(await doc.evaluate(()=>document.documentElement.scrollWidth),320)
            await offline.close()
          }
        }
        assert.equal(downloads.length,2)
      }
    }
    assert.deepEqual(errors,[])
  }finally{await ctx.close()}
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{
    await check(browser,1470,'zh','light')
    await check(browser,390,'zh','dark')
    await check(browser,320,'en','light')
    await check(browser,1024,'zh','light',{lag:'1',x:'gdp_real_growth',y:'unemployment_rate',ty:'pp_change'},'lag')
    await check(browser,1280,'en','dark',{mode:'cross_section',x:'internet_users_pct',y:'account_ownership_pct'},'cross')
  }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
