// Check the actual selected country text, not just document overflow, in mobile Chrome.
const assert=require('node:assert/strict')
const fs=require('node:fs')
const {chromium}=require('playwright-core')
const [port,out,...tasks]=process.argv.slice(2)
assert(/^\d+$/.test(port)&&tasks.length&&tasks.every(t=>['labels','rerank','base','rates','legacyText'].includes(t)))
const origin='http://127.0.0.1:'+port
fs.mkdirSync(out,{recursive:true})

async function run(b,task){
  const en=['labels','rerank','legacyText'].includes(task)
  const width=['labels','base'].includes(task)?320:390
  const viewport={width,height:width===320?680:844}
  const c=await b.newContext({serviceWorkers:'block',isMobile:true,hasTouch:true,viewport,reducedMotion:'reduce',
    colorScheme:width===320?'dark':'light',locale:en?'en-US':'zh-CN'})
  const p=await c.newPage()
  p.setDefaultTimeout(8000)
  if(en)await p.addInitScript(()=>localStorage.setItem('macropulse.locale.v1','en'))
  const report={task,port,locale:en?'en-US':'zh-CN',viewport,chrome:b.version(),steps:[],calls:[],errors:[]}
  p.on('pageerror',err=>report.errors.push(err.message))
  await c.route('**/*',r=>{
    const req=r.request(),url=new URL(req.url())
    if(url.origin!==origin||req.method()!=='GET'){report.errors.push(url.pathname);return r.abort()}
    if(url.pathname.startsWith('/api/'))report.calls.push(url.pathname)
    return r.continue()
  })
  const at=s=>p.locator(s)
  const country=at('.topicControls .storyCountry select')
  const file=tag=>out+'/'+task+'-'+tag
  const collect=async(tag,iso,year,full=false)=>{
    await country.waitFor()
    await p.evaluate(()=>document.fonts.ready)
    await p.evaluate(()=>scrollTo(0,0))
    const state=await p.evaluate(()=>{
      const chosen=document.querySelector('.topicControls .storyCountry select')
      const g=chosen.getBoundingClientRect(),style=getComputedStyle(chosen)
      const context=document.createElement('canvas').getContext('2d')
      context.font=[style.fontWeight,style.fontSize,style.fontFamily].join(' ')
      const title=chosen.selectedOptions[0].textContent
      const need=context.measureText(title).width+parseFloat(style.paddingInlineStart)+
        parseFloat(style.paddingInlineEnd)+parseFloat(style.gap||0)+11
      const controls=[...document.querySelectorAll('.topicControls button,.topicControls select')].map(el=>{
        const {left,right,top,bottom,width,height}=el.getBoundingClientRect()
        return {left,right,top,bottom,width,height}
      })
      return {title,need,width:g.width,iso:chosen.value,controls,
        year:document.querySelector('.topicFinding b').textContent,
        headline:document.querySelector('.topicStudy h1').innerText,
        values:[...document.querySelectorAll('.topicValue')].map(n=>n.innerText),
        lang:document.documentElement.lang,theme:document.documentElement.dataset.theme,query:location.search,
        overflow:document.documentElement.scrollWidth>innerWidth+1}
    })
    report.steps.push({tag,...state})
    await p.screenshot({path:file(tag+'.png'),timeout:20000})
    if(full)await p.screenshot({path:file(tag+'-full.png'),timeout:20000,fullPage:true})
    assert.equal(state.iso,iso)
    assert.equal(state.year,String(year))
    assert(!state.overflow)
    assert(state.need<=state.width+1,JSON.stringify([state.need,state.width]))
    assert.equal(state.controls.length,4)
    for(const r of state.controls)assert(r.width>=44&&r.height>=44)
    return state
  }
  try{
    if(task==='legacyText'){
      const prefix=origin+'/?country=CHN&metric=unemployment_rate&range='
      for(const range of ['10Y','5Y']){
        await p.goto(prefix+range+'&page=comparison&peer=USA')
        const text=await at('.finding41 .summaryText').innerText()
        await p.getByRole('button',{name:'Check the mean ranking',exact:true}).click()
        const explanation=await at('.gapDetail strong').innerText()
        report.steps.push({range,text,explanation})
        await p.screenshot({path:file(range+'.png'),timeout:20000,fullPage:true})
        if(range==='10Y'){
          assert.match(text,/no clear reversal at this precision/)
          assert.match(explanation,/0 reversals in 11 single-year exclusions/)
        }else{
          assert.match(text,/can reverse the ranking/)
          assert.match(explanation,/2 reversals in 6 single-year exclusions/)
        }
      }
    }else if(task==='labels'){
      await p.goto(origin+'/?story=prices&country=GBR&year=2013&topicEnd=2022&topicMode=1&home=1')
      await collect('fixed','GBR',2013)
    }else if(task==='base'){
      await p.goto(origin+'/?story=prices&country=DEU&year=2020&topicEnd=2022')
      const s=await collect('initial','DEU',2020,true)
      await at('.topicMode button').last().tap()
      const alternate=await collect('alternate','DEU',2020,true)
      assert.deepEqual(alternate.values,s.values)
      const session=await c.newCDPSession(p)
      await session.send('Emulation.setPageScaleFactor',{pageScaleFactor:2})
      await at('.topicDates button').first().press('Enter')
      await at('.topicBand').last().scrollIntoViewIfNeeded()
      const zoom=await p.evaluate(()=>({factor:visualViewport.scale,
        year:document.querySelector('.topicFinding b').textContent,
        index:document.querySelectorAll('.topicValue')[1].innerText,query:location.search}))
      report.steps.push({zoom})
      await p.screenshot({path:file('zoom.png'),timeout:20000})
      assert.equal(zoom.factor,2)
      assert.equal(zoom.year,'2013')
      assert.match(zoom.index,/2012.*100[\s\S]*101.5/)
      assert.match(zoom.query,/topicEnd=2022/)
      await session.send('Emulation.setPageScaleFactor',{pageScaleFactor:1})
      await at('.topicControls>select').selectOption({label:'2020'})
      await at('.topicMode button').first().tap()
      const restored=await collect('restore','DEU',2020,true)
      assert.deepEqual(restored.values,s.values)
      assert.equal(restored.query,s.query)
    }else if(task==='rates'){
      await p.goto(origin+'/?story=rates&country=CHN&year=2023&topicEnd=2024')
      await collect('initial','CHN',2023,true)
    }else{
      // In the same 2015–2024 window, Mexico reverses a run of policy hikes,
      // UK growth turns upward, Japanese inflation turns, and German jobs turn.
      await p.goto(origin+'/?story=home&country=MEX&topicEnd=2024')
      const check=async(iso,key,tag=iso)=>{
        await at('.topicTabs [aria-current=page][href*="story='+key+'"]').waitFor()
        assert.equal(new URL(p.url()).search,'?story=home&country='+iso+'&topicEnd=2024')
        if(key==='jobs'){
          const selected=await at('.feature .storyCountry select').inputValue()
          assert.equal(selected,iso)
          report.steps.push({tag,selected,key,query:new URL(p.url()).search})
          return
        }
        const s=await collect(tag,iso,2024)
        if(key==='rates')assert.match(await at('.topicFinding').innerText(),/GDP 2024–2025/)
        assert(s.headline.includes('2024'))
      }
      await check('MEX','rates')
      for(const [iso,key] of [['GBR','growth'],['JPN','prices'],['DEU','jobs']]){
        await country.selectOption(iso)
        await check(iso,key)
      }
      await p.goBack()
      await check('JPN','prices','back')
    }
    assert.deepEqual(report.errors,[])
    report.passed=true
    console.log('PASS',task)
  }catch(e){
    report.failure=e.stack
    await p.screenshot({path:file('failed.png'),timeout:20000})
    console.error('FAIL',task,e.message)
    process.exitCode=1
  }finally{
    fs.writeFileSync(file('result.json'),JSON.stringify(report,null,2))
    await c.close()
  }
}
;(async()=>{
  const b=await chromium.launch({channel:'chrome'})
  try{for(const t of tasks)await run(b,t)}finally{await b.close()}
})()
