const {chromium}=require('playwright-core'),a=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs')
const [port,folder,...only]=process.argv.slice(2),origin='http://127.0.0.1:'+port
fs.mkdirSync(folder,{recursive:true})
async function run(browser,task,width,lang,dark){
  const mobile=width<600, height=mobile?width===320?640:890:900
  const ctx=await browser.newContext({viewport:{width,height},locale:lang==='zh'?'zh-CN':'en-US',hasTouch:mobile,isMobile:mobile,
    colorScheme:dark?'dark':'light',serviceWorkers:'block',reducedMotion:'reduce'})
  const p=await ctx.newPage(),obs=[],errors=[],calls=[],mark='LOCAL-MARKER-'+task,at=s=>p.locator(s).first()
  const snap=async id=>p.screenshot({path:path.join(folder,task+'-'+id+'.png'),animations:'disabled'})
  const click=async s=>mobile?at(s).tap():at(s).press('Enter')
  const field=at('.studyHome input'),query=k=>new URL(p.url()).searchParams.get(k)
  p.setDefaultTimeout(8000)
  await ctx.addInitScript(lang=>localStorage.setItem('macropulse.locale.v1',lang),lang)
  p.on('pageerror',e=>errors.push(e.message))
  await ctx.route('**/*',route=>{
    const req=route.request(),url=new URL(req.url())
    if(req.method()!=='GET'||url.origin!==origin||decodeURIComponent(req.url()).includes(mark)){errors.push(url.pathname);return route.abort()}
    if(url.pathname.startsWith('/api/'))calls.push(url.pathname)
    return route.continue()
  })
  try{
    if(task==='aliases'){
      await p.goto(origin+'/?page=overview&country=DEU&metric=cpi_inflation')
      await at('.charts').waitFor()
      for(const label of ['研究室','提问与分析','Research lab','Ask & analyze']){
        await p.keyboard.press('Control+k')
        const q=at('dialog.search .picker input')
        await q.fill(label)
        await p.getByRole('dialog').getByRole('button',{name:'提问与分析',exact:true}).waitFor()
        await q.press('Enter')
        await p.locator('dialog.search').waitFor({state:'detached'})
        await at('.analysisIndex').waitFor()
        a.equal(query('country'),'DEU')
        a.equal(query('metric'),'cpi_inflation')
        a.equal(query('page'),'research')
      }
    }else{
      const start=mobile?'?page=overview&country=USA&metric=unemployment_rate':'?page=overview&country=CHN&metric=cpi_inflation'
      await p.goto(origin+'/'+start)
      await at('.charts').waitFor()
      const nav=mobile?'.phoneBar [data-to=research]':'aside [data-view=research]'
      a.equal(await at(nav).innerText(),lang==='zh'?(mobile?'分析':'提问与分析'):(mobile?'Analyze':'Ask & analyze'))
      await click(nav)
      await at('.analysisIndex').waitFor()
      await at('.csvImport').waitFor()
      await p.evaluate(()=>document.fonts.ready)
      const check=await p.evaluate(()=>{
        const ask=document.querySelector('.studyHome input'),style=getComputedStyle(ask),c=document.createElement('canvas').getContext('2d')
        c.font=style.font
        const width=c.measureText(ask.placeholder).width,space=ask.clientWidth-parseFloat(style.paddingLeft)-parseFloat(style.paddingRight)
        const n=[...document.querySelectorAll('.analysisIndex button')]
        return {width,space,main:document.documentElement.scrollWidth-innerWidth,heading:document.title,
          tasks:n.map(x=>({text:x.innerText,pass:x.clientWidth>=x.scrollWidth-1&&x.getBoundingClientRect().bottom<innerHeight-60&&x.offsetHeight>=44})),
          csv:document.querySelector('.csvImport').getBoundingClientRect().bottom,
          overflow:[...document.querySelectorAll('.heading,.labMenu,.headerTools,.studyHome,.studyExamples,.localEntry,.localActions,.guideTitle,.jResearchLinks')].filter(el=>el.clientWidth+1<el.scrollWidth).map(el=>el.className)}
      })
      await snap('start');obs.push(check)
      a.equal(check.main,0);a.equal(check.tasks.length,4);a(check.tasks.every(t=>t.pass))
      a(check.width<=check.space,'placeholder cut');a.deepEqual(check.overflow,[]);a(check.csv<=height-(mobile?60:0))
      a(!/研究室|Research lab/i.test(check.heading))
      a.equal(await field.inputValue(),'')
      a(!calls.includes('/api/research'))
      if(task!=='compact'){
        const initial=p.url()
        await field.fill(mark)
        for(const key of mobile?['pair','factors']:['overview','comparison','setup']){
          const target='#analyze-'+key
          const ready={overview:'.lead .plot',comparison:'.cmp-result',pair:'.studyFigure',factors:'.factorResults',setup:'.manualPlan select'}
          await click(target);await at(ready[key]).waitFor()
          a.equal(query('country'),mobile?'USA':'CHN')
          if(key==='comparison'||key==='overview')a.equal(query('metric'),'cpi_inflation')
          if(key==='setup')a((await p.locator('.manualPlan select').count())>=5)
          if(key==='pair'||key==='factors')a.equal(await p.locator('.analysisIndex:visible').count(),0)
          if(key==='factors')a.equal(await p.locator('.csvAnalysis:visible').count(),0)
          await snap(key)
          obs.push({key,focus:await p.evaluate(()=>document.activeElement.id),date:query('start')})
          if(key==='comparison')await click('.returnFromComparison')
          else if(key==='setup')await click('.sourceTools .labReturn')
          else await p.goBack()
          await field.waitFor()
          await at(target+':focus').waitFor()
          a.equal(p.url(),initial);a.equal(await field.inputValue(),mark)
          a(!(await p.evaluate(m=>JSON.stringify([location.href,history.state,localStorage,sessionStorage]).includes(m),mark)))
        }
        if(mobile)await snap('resumed')
      }
    }
    a.deepEqual(errors,[]);console.log('PASS',task,width,lang)
  }catch(e){
    await snap('debug').catch(()=>{})
    console.error('FAIL',task,e.message.slice(0,400),e.stack.split('\n').filter(line=>line.includes('tasks.cjs')).slice(0,2))
    process.exitCode=1
  }finally{
    fs.writeFileSync(path.join(folder,task+'.json'),JSON.stringify({chrome:browser.version(),obs,calls,errors},null,2))
    await ctx.close()
  }
}
;(async()=>{
 const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
 try{for(const row of [['touch',390,'zh',false],['keyboard',1440,'zh',false],['aliases',1060,'zh',false],['compact',320,'zh',true]])
  if(!only.length||only.includes(row[0]))await run(b,...row)
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
