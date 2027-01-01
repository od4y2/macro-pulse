const {chromium}=require('playwright-core'),a=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const [port,out,...names]=process.argv.slice(2),base='http://127.0.0.1:'+port+'/'
fs.mkdirSync(out,{recursive:true})
;(async()=>{
const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
try{
for(const [name,width,height,lang,dark] of [['mobile',390,890,'zh',false],['desktop',1440,900,'zh',false],['small',320,640,'en',true]]){
 if(names.length&&!names.includes(name))continue
 const mobile=width<600,ctx=await browser.newContext({viewport:{width,height},hasTouch:mobile,isMobile:mobile,locale:lang==='zh'?'zh-CN':'en-US',colorScheme:dark?'dark':'light',reducedMotion:'reduce',serviceWorkers:'block'})
 const p=await ctx.newPage(),logs=[],problems=[],at=s=>p.locator(s).first(),tap=async s=>mobile?at(s).tap():at(s).press('Enter')
 const shot=id=>p.screenshot({path:path.join(out,name+'-'+id+'.png'),animations:'disabled'})
 const check=async id=>{
   await p.evaluate(()=>document.fonts.ready)
   const info=await p.evaluate(()=>({overflow:document.documentElement.scrollWidth-innerWidth,scroll:scrollY,
   badWidth:[...document.querySelectorAll('.analysisIndex button,.studyPrompts button,.studyExamples a,.manualPlan,.guideGrid,.guideAxis,.manualPlan label,.localEntry,.labMenu,.sourceTools')].filter(el=>el.clientWidth&&el.scrollWidth>el.clientWidth+2).map(el=>el.className)}))
   await shot(id);logs.push({id,...info});a.equal(info.overflow,0);a.deepEqual(info.badWidth,[])
 }
 p.setDefaultTimeout(7000);p.on('pageerror',e=>problems.push(e.message))
 await ctx.addInitScript(lang=>localStorage.setItem('macropulse.locale.v1',lang),lang)
 await ctx.route('**/*',r=>{const q=r.request();if(q.url().startsWith(base)&&q.method()==='GET')return r.continue();problems.push('unexpected request');return r.abort()})
 try{
   await p.goto(base+'?page=research&country='+(name==='mobile'?'USA':'CHN'))
   await at('.analysisIndex').waitFor();await at('.localEntry').waitFor();await at('.topicQuestions').waitFor()
   await check('index')
   if(name==='mobile'){
     await tap('.topicQuestions')
     await at('.guideExamples').waitFor()
     a((await p.locator('.guideExamples button').count())>=8)
     await p.goBack()
     await at('#analyze-setup').waitFor()
   }
   await tap('#analyze-setup');await at('#manual-title').waitFor()
   a.equal(await p.locator('.guideAsk,.guideExamples').count(),0)
   a.equal(await p.locator('.manualPlan .guideAxis').count(),2)
   await check('form')
   if(name==='desktop'){
     await at('.manualPlan input[type=date]').fill('2010-01-01')
     await at('.sourceTools .copy:disabled,.sourceTools button.secondary:disabled').waitFor()
     await tap('.manualPlan .labPrimary')
     await at('.studyFigure').waitFor()
     const opt=JSON.parse(new URL(p.url()).searchParams.get('opt_study'))
     a.equal(opt.start,'2010-01-01')
     a.equal(new URL(p.url()).searchParams.get('country'),'CHN')
     logs.push({opt});await check('result')
   }else{
     await tap('.sourceTools .labReturn')
     await at('#analyze-setup:focus').waitFor()
   }
   a.deepEqual(problems,[]);console.log('PASS',name,lang)
 }catch(e){await shot('error').catch(()=>{});console.error(name,e.message.slice(0,260),e.stack.split('\n').filter(l=>l.includes('manual.cjs')).slice(0,2));process.exitCode=1}
 finally{fs.writeFileSync(path.join(out,name+'.json'),JSON.stringify({browser:browser.version(),logs,problems},null,2));await ctx.close()}
}
}finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1})
