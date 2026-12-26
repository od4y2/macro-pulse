// Research tools, same-session drafts and older case links. Fresh local profiles only.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const {origin}=require('./continuity.cjs')
const home=origin+'/?page=research&country=USA'
const library=origin+'/?page=research&lab=cases&country=USA'
const custom=origin+'/?page=research&guide=1&factors=1&country=USA&start=1998&end=2023&write=1'
const question='LAB_UNSUBMITTED_QUESTION'
const note='LAB_UNSAVED_FACTOR_NOTE'
const leaked=text=>text.includes(question)||text.includes(note)

async function check(browser,width,locale){
  const mobile=width<500
  const context=await browser.newContext({viewport:{width,height:mobile?width===320?720:844:900},
    hasTouch:mobile,isMobile:mobile,locale:locale==='zh'?'zh-CN':'en-US',
    serviceWorkers:'block',reducedMotion:'reduce'})
  try{
    const errors=[]
    let factors=0
    await context.addInitScript(lang=>{if(window===window.top)localStorage.setItem('macropulse.locale.v1',lang)},locale)
    await context.route('**/*',route=>{
      const request=route.request(),url=new URL(request.url())
      if(url.origin!==origin||request.method()!=='GET'||leaked(decodeURIComponent(url.href))){
        errors.push('Unexpected request')
        return route.abort()
      }
      if(url.pathname==='/api/research'&&url.searchParams.get('factors')==='1')factors++
      return route.continue()
    })
    const page=await context.newPage()
    page.setDefaultTimeout(16000)
    page.on('pageerror',error=>errors.push(leaked(error.message)?'Draft in error':error.message))
    page.on('console',message=>{if(leaked(message.text()))errors.push('Draft in console')})
    const at=selector=>page.locator(selector)
    const tab=id=>at('.labMenu [data-lab='+id+']')
    const select=control=>mobile?control.tap():control.click()
    const params=()=>new URL(page.url()).searchParams
    const ask=at('.studyHome input'),draft=at('.factorNote')
    const years=at('.factorSetup input[type=number]')
    const first=at('.caseLibrary .caseCard').first(),back=at('.caseLibrary .caseBack')
    async function privacy(){
      const clean=await page.evaluate(markers=>{
        const state=JSON.stringify([decodeURIComponent(location.href),history.state,localStorage,sessionStorage])
        return markers.every(marker=>!state.includes(marker))
      },[question,note])
      assert.ok(clean,'An unsubmitted draft left the form')
      assert.deepEqual(errors,[])
    }
    async function menu(active,scroll=false){
      await at('.labMenu [data-lab='+active+'][aria-pressed=true]').waitFor()
      if(active==='ask')await at('.localEntry').waitFor()
      assert.equal(await at('.localEntry').count(),Number(active==='ask'))
      assert.equal(await at('.csvSources,.csvAnalysis').count(),0,'No CSV started')
      assert.equal(await at('.labMenu [data-lab][aria-pressed=true]').count(),1)
      assert.equal(await at('.labMenu [data-lab]').count(),4)
      assert.equal(await page.locator('html').getAttribute('lang'),locale==='zh'?'zh-CN':'en')
      const issues=await page.evaluate(async scroll=>{
        await document.fonts.ready
        if(scroll)window.scrollTo({top:document.documentElement.scrollHeight,behavior:'instant'})
        await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))
        const issues=[]
        if(document.documentElement.scrollWidth>innerWidth+1)issues.push('page overflow')
        if(scroll&&scrollY===0)issues.push('expected a long page')
        for(const key of ['ask','pair','factors','cases']){
          const el=document.querySelector('.labMenu [data-lab='+key+']')
          if(!el){issues.push('missing '+key);continue}
          const r=el.getBoundingClientRect()
          const hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)
          if(!r.width||!r.height||r.left< -1||r.right>innerWidth+1||r.top< -1||r.bottom>innerHeight||
              el.scrollWidth>el.clientWidth+2||!el.contains(hit))issues.push('clipped or covered '+key)
        }
        return issues
      },scroll)
      assert.deepEqual(issues,[],width+' '+locale+' '+active+' '+issues.join(', '))
      await privacy()
    }
    async function list(){
      await first.waitFor()
      assert.equal(await at('.caseCard').count(),4)
      if(locale==='zh')assert.match(await first.innerText(),/美国失业率.*CPI.*吗？/)
      await menu('cases')
      assert.equal(params().get('country'),'USA')
      assert.equal(params().has('opt_report'),false)
      assert.ok(await back.isHidden())
    }
    async function detail(report){
      await back.waitFor()
      await menu('cases')
      const selected=JSON.parse(params().get('opt_report'))
      assert.ok(selected?.case)
      if(report)assert.deepEqual(selected,report)
      return selected
    }
    async function checkDraft(start){
      await draft.waitFor()
      assert.equal(await years.first().inputValue(),start)
      assert.equal(await draft.inputValue(),note)
      assert.notEqual(params().get('start'),start)
      await menu('factors')
    }

    await page.goto(home)
    await ask.waitFor()
    await menu('ask')
    await ask.fill(question)
    await select(tab('factors'))
    await draft.waitFor()
    await years.first().fill('1999')
    await draft.fill(note)
    await menu('factors',true)
    const applied=page.url(),runs=factors
    await select(tab('factors'))
    await checkDraft('1999')
    assert.equal(page.url(),applied)
    assert.equal(factors,runs)

    await select(tab('cases'))
    await list()
    await select(tab('cases'))
    await list()
    await select(first)
    const report=await detail()
    const detailURL=page.url()
    await page.goBack()
    await list()
    await page.goForward()
    await detail(report)
    await select(back)
    await list()
    await page.goBack()
    await checkDraft('1999')
    await page.goBack()
    await ask.waitFor()
    await menu('ask')
    assert.equal(await ask.inputValue(),question)

    await select(at('.studyExamples a[href*="write=1"]'))
    await draft.waitFor()
    assert.equal(params().get('write'),'1')
    assert.ok(await at('.factorResults').isHidden())
    await select(at('.sourceTools .labReturn'))
    await ask.waitFor()
    assert.equal(await ask.inputValue(),question)
    await privacy()

    // Reopening a public address in a new document must not require a prior tab visit.
    await page.goto(library)
    await list()
    await page.reload()
    await list()
    await page.goto(detailURL)
    await detail(report)
    await page.reload()
    await detail(report)
    await page.goto(home+'&opt_report='+encodeURIComponent(JSON.stringify(report)))
    await detail(report)
    await select(back)
    await list()
    await select(tab('pair'))
    await at('.studyFigure').first().waitFor()
    await menu('pair',true)

    // Selecting the active tool must not turn this custom, blind run into the default study.
    await page.goto(custom)
    await draft.waitFor()
    await menu('factors')
    assert.equal(await years.first().inputValue(),'1998')
    assert.equal(await years.last().inputValue(),'2023')
    await years.first().fill('2001')
    await draft.fill(note)
    const customRuns=factors
    await select(tab('factors'))
    await checkDraft('2001')
    await select(tab('cases'))
    await list()
    await select(tab('factors'))
    await checkDraft('2001')
    for(const [key,value] of new URL(custom).searchParams)assert.equal(params().get(key),value,key)
    assert.equal(await years.last().inputValue(),'2023')
    assert.ok(await at('.factorResults').isHidden())
    assert.equal(factors,customRuns)
    await privacy()
    console.log('PASS',width,locale,'sticky tools, drafts, history, case links and custom write-first settings')
  }finally{await context.close()}
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{
    for(const [width,locale] of [[1440,'zh'],[390,'zh'],[320,'zh'],[320,'en']])
      if(!process.argv[3]||process.argv.slice(3).includes(width+locale))await check(browser,width,locale)
  }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
