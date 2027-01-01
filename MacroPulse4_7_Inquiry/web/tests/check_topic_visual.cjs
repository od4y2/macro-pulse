// Layout and chart coordinates only. Numeric/CSV/lab paths are in check_topic_modes45.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const {mkdir,writeFile}=require('node:fs/promises')
const heading=process.argv.includes('--heading')
const [port,dir,...topics]=process.argv.slice(2).filter(s=>s!=='--heading')
if(!/^\d{4,5}$/.test(port)||!dir||!topics.length||topics.some(t=>!['prices','growth','rates'].includes(t)))throw Error('Arguments')
const base='http://127.0.0.1:'+port+'/'
async function task(browser,topic){
  const prices=topic==='prices',growth=topic==='growth',rates=topic==='rates',width=prices?320:growth?1440:390
  const viewport={width,height:prices?680:growth?900:844}
  const c=await browser.newContext({viewport,locale:growth?'en-US':'zh-CN',isMobile:!growth,hasTouch:!growth,
    colorScheme:prices?'dark':'light',reducedMotion:'reduce',serviceWorkers:'block'})
  const p=await c.newPage(),at=s=>p.locator(s)
  if(growth)await p.addInitScript(()=>localStorage.setItem('macropulse.locale.v1','en'))
  p.setDefaultTimeout(6000)
  const out={topic,viewport,version:browser.version(),errors:[],passed:false}
  const country=rates?'CHN':'DEU',selected=rates?2023:2020
  const snap=[]
  p.on('pageerror',e=>out.errors.push(e.message))
  p.on('response',r=>{if(new URL(r.url()).pathname==='/api/overview')snap.push(r.json().catch(()=>null))})
  await p.route('**/*',route=>{
    const req=route.request()
    if(req.url().startsWith(base)&&req.method()==='GET')return route.continue()
    out.errors.push('unexpected request');return route.abort()
  })
  const act=t=>growth?t.press('Enter'):t.tap()
  const year=at('.topicDates [aria-pressed=true]')
  const mode=i=>at('.topicMode button').nth(i)
  const shot=async tag=>{
    await p.evaluate(async()=>{await document.fonts.ready;scrollTo(0,0)})
    await p.waitForTimeout(160)
    const path=dir+'/topics-'+topic+'-'+width+'-final'+tag
    await p.screenshot({path:path+'.png'})
    if(!tag)await p.screenshot({path:path+'-full.png',fullPage:true})
    return path.split('/').at(-1)
  }
  try{
    await p.goto(base+(prices?'?story=prices&country=DEU&year=2020&topicEnd=2022':'?story=jobs&country='+country))
    if(!prices){
      await act(at('.topicTabs a[href*="story='+topic+'"]'))
      await at('.topicControls>select').selectOption({label:String(selected)})
    }
    await year.waitFor()
    const data=await snap.at(-1)
    out.batch=data.batch_id.slice(0,12)
    assert.equal(out.batch,'c30d501ea409')
    const cards=data.economies.find(e=>e.iso===country).cards
    const raw=(id,y,month='01')=>cards.find(c=>c.indicator_id===id).points.find(p=>p.period===y+'-'+month+'-01')?.value
    const g=y=>raw('gdp_real_growth',y),u=y=>raw('unemployment_rate',y),r=y=>raw('policy_rate_international',y,'12')
    const years=await at('.topicDates button').evaluateAll(list=>list.map(b=>+b.innerText.slice(0,4)))
    const scale=(x,min,max)=>100*(x-min)/(max-min)
    for(const [tag,key] of [['',0],['-alternate',1],['-restore',0]]){
      if(tag)await act(mode(key))
      const info=out[tag||'default']={file:await shot(tag)}
      if(heading){
        info.controls=await mode(key).boundingBox()
        info.heading=await at('.topicStudy h1').evaluate(el=>{
          const line=parseFloat(getComputedStyle(el).lineHeight)
          return {text:el.innerText,lines:el.offsetHeight/line,layout:getComputedStyle(el).display,
            phrases:[...el.children].map(s=>s.offsetHeight/line)}
        })
        assert.equal(info.heading.layout,'block')
        if(rates)assert.equal(info.heading.text.replace(/\s/g,''),'2023年末利率下降，'+(key?'两年后增速加快':'一年后增速放缓'))
        assert.ok(info.heading.phrases.every(v=>v<=1.1))
        assert.ok(info.heading.lines<2.1)
        assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
        continue
      }
      const selectedLabel=await year.getAttribute('aria-label')
      assert.ok(selectedLabel.startsWith(String(selected)))
      if(rates)assert.ok(selectedLabel.includes(String(selected+1+key)))
      info.readout=await at('.topicDates').ariaSnapshot()
      info.controls=await mode(key).boundingBox()
      info.answer=await at('.topicStudy h1').innerText()
      info.body=await at('.topicStudy>p').allInnerTexts()
      assert.equal(await at('.studySave').count(),1)
      const geometry=await at('.topicDates button').evaluateAll(buttons=>buttons.map(b=>[b.offsetWidth,b.offsetHeight]))
      assert.ok(geometry.every(([w,h])=>w>=44&&h>=44))
      info.yearTarget=geometry[0]
      assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
      if(growth){
        const label=await at('.topicScatter em').boundingBox()
        info.label=label
        assert.ok(label.width>label.height&&label.height<=21)
        assert.equal(await at('.topicScatter em').innerText(),String(selected))
        if(key)assert.match(await at('.topicQuestion').innerText(),/above its sample average/)
      }
      if(tag==='-restore')break
      const xs=years.map(y=>prices?raw('cpi_inflation',y):growth?g(y):r(y)-r(y-1))
      let level=100
      const ys=years.map((y,i)=>prices?(level*=1+xs[i]/100):growth?u(y)-(key?0:u(y-1)):g(y+key+1)-g(y+key))
      if(growth){
        const coords=await at('.topicScatter button').evaluateAll(buttons=>buttons.map(b=>[parseFloat(b.style.left),parseFloat(b.style.bottom)]))
        assert.equal(coords.length,10)
        const max=([x,y],i)=>Math.max(Math.abs(x-scale(xs[i],Math.min(...xs),Math.max(...xs))),Math.abs(y-scale(ys[i],Math.min(...ys),Math.max(...ys))))
        info.coordinateError=Math.max(...coords.map(max))
        assert.ok(info.coordinateError<.001)
        assert.equal(await at('.topicScatter svg polyline').count(),1)
      }else{
        info.barErrors=[]
        for(const [axis,values] of [xs,ys].entries()){
          const band=at('.topicBand').nth(axis)
          const baseline=prices&&axis?100:0
          const valid=values.filter(Number.isFinite)
          const project=v=>scale(v,Math.min(baseline,...valid),Math.max(baseline,...valid))
          const dom=await band.locator('.topicBars button').evaluateAll(buttons=>buttons.map(b=>{
            const mark=b.querySelector('i')
            return mark?[parseFloat(mark.style.bottom),parseFloat(mark.style.height)]:null
          }))
          const errs=dom.map((pair,i)=>{
            const value=values[i]
            if(!Number.isFinite(value)){assert.equal(pair,null);return 0}
            const min=project(Math.min(baseline,value)),max=project(Math.max(baseline,value))
            return Math.max(Math.abs(pair[0]-min),Math.abs(pair[0]+pair[1]-max))
          })
          assert.equal(errs.length,10)
          info.barErrors.push(Math.max(...errs))
          assert.ok(Math.max(...errs)<.001)
        }
      }
      if(prices&&key){
        const cdp=await c.newCDPSession(p)
        await cdp.send('Emulation.setPageScaleFactor',{pageScaleFactor:1.5})
        out.pinch=await p.evaluate(()=>visualViewport.scale)
        assert.ok(out.pinch>=1.49)
        assert.match(await year.getAttribute('aria-label'),/2012.*100.*108\.54/)
        await cdp.send('Emulation.setPageScaleFactor',{pageScaleFactor:1})
        await cdp.detach()
      }
    }
    out.shift=Math.abs(out.default.controls.y-out['-alternate'].controls.y)
    assert.ok(out.shift<=2,'control shift '+out.shift)
    if(heading){
      assert.deepEqual(out.errors,[])
      assert.equal(out.default.heading.text,out['-restore'].heading.text)
      out.passed=true
      return
    }
    if(!growth){
      await year.press('Home')
      assert.ok((await year.getAttribute('aria-label')).startsWith(String(years[0])))
      await year.press('End')
      assert.ok((await year.getAttribute('aria-label')).startsWith(String(years.at(-1))))
      await year.press('ArrowUp')
      assert.ok((await year.getAttribute('aria-label')).startsWith(String(years.at(-2))))
      assert.equal(await year.evaluate(el=>el===document.activeElement),true)
      assert.equal(await at('.topicBand button[aria-pressed=true]').count(),2)
    }else{
      await year.press('ArrowDown')
      await at('.topicScatter button[title^="2020"]').click()
      assert.equal(await at('.topicScatter em').innerText(),'2020')
    }
    if(prices){
      await act(at('.topicTabs a[href*="story=jobs"]'))
      await at('.topicTabs [aria-current=page][href*="story=jobs"]').waitFor()
      await act(at('.topicTabs a[href*="story=prices"]'))
      assert.ok((await year.getAttribute('aria-label')).startsWith('2021'))
      await p.waitForFunction(()=>document.activeElement?.matches('.topicTabs [aria-current=page]'))
      out.tabFocus=true
    }
    assert.deepEqual(out.errors,[])
    out.passed=true
  }catch(e){
    out.failure=e.stack
    await p.screenshot({path:dir+'/'+topic+'-failure.png'})
    console.error(e)
    process.exitCode=1
  }finally{
    await writeFile(dir+'/'+topic+'.json',JSON.stringify(out,null,2))
    console.log(topic,out.passed)
    await c.close()
  }
}
;(async()=>{
  await mkdir(dir,{recursive:true})
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{for(const topic of topics)await task(browser,topic)}finally{await browser.close()}
})()
