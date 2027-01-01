// Local-only journeys, with a fresh profile for each distinct case.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const {mkdirSync}=require('node:fs')
const [port,out,...cases]=process.argv.slice(2)
assert.ok(/^\d{4,5}$/.test(port)&&+port<65536)
const origin='http://127.0.0.1:'+port
mkdirSync(out,{recursive:true})
async function check(b,task){
 const width=task==='narrow'||task==='plan'?320:task==='keyboard'||task==='board'||task==='search'?1440:390
 const touch=width!==1440
 const c=await b.newContext({viewport:{width,height:touch?width===320?680:844:900},colorScheme:task==='narrow'?'dark':'light',
   isMobile:touch,hasTouch:touch,serviceWorkers:'block',locale:'zh-CN',reducedMotion:'reduce'})
 const p=await c.newPage(),errors=[],calls=[]
 p.setDefaultTimeout(4800)
 p.on('pageerror',e=>errors.push(e.message))
 let fail=task==='fallback',delay=false
 await c.route('**/*',async r=>{
   const req=r.request(),u=new URL(req.url())
   if(req.method()!=='GET'||u.origin!==origin){errors.push(u.pathname);return r.abort()}
   if(u.pathname==='/api/labor'){
     calls.push(u.search)
     if(fail&&u.searchParams.has('share')){fail=false;return r.fulfill({status:503,json:{}})}
     if(delay&&u.searchParams.get('year')==='2018')await new Promise(done=>setTimeout(done,250))
   }
   return r.continue()
 })
 if(task==='narrow')await p.addInitScript(()=>{Storage.prototype.setItem=()=>{throw Error('denied')}})
 const el=s=>p.locator(s).first()
 const activate=async s=>touch?el(s).tap():el(s).press('Enter')
 const fit=async()=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
 const capture=async name=>{
   await p.evaluate(async()=>{await document.fonts.ready;await new Promise(d=>requestAnimationFrame(()=>requestAnimationFrame(d)))})
   await fit();await p.screenshot({path:out+'/'+name+'-'+width+'.png'})
 }
 const chart='.yearsPlot button',button='.yearsAction',joint='.jointLink:visible'
 const confirmed=y=>p.waitForFunction(y=>document.querySelector('.storyAction')?.href.includes('laborYear='+y)&&
    !document.querySelector('.storyMeta button').disabled,y)
 const select=y=>chart+'[aria-label^="'+y+' "]'
 const focused=s=>p.waitForFunction(s=>document.activeElement?.matches(s),s)
 try{
   const reply=p.waitForResponse(r=>r.url().includes('/api/labor?'))
   await p.goto(origin+'/')
   await confirmed(2025)
   const data=await (await reply).json()
   assert.equal(data.batch_id.slice(0,12),'c30d501ea409')
   assert.equal(data.timeline.filter(([y])=>y>=2016&&y<=2025&&y).length,10)
   assert.deepEqual(calls,['?country=CHN&year=latest'])
   if(['touch','keyboard','narrow'].includes(task)){
     if(!touch)await capture('home')
     if(task!=='touch'){
       await activate('.languageSwitch [lang=en]')
       await p.waitForFunction(()=>document.documentElement.lang.startsWith('en'))
     }
     const name=task==='keyboard'?'-en':''
     await capture('home'+name)
     assert.equal(await p.locator(chart).count(),10)
     assert.match(await el('.yearsPanel').innerText(),/9\s*\/\s*10/)
     assert.equal(await p.locator(chart+'[data-split]').count(),1)
     assert.match(await el(chart+'[data-split]').getAttribute('aria-label'),/2023.*−0.310.*\+0.889/)
     assert.ok(await p.locator('.yearsPlot i').evaluateAll(a=>a.length===20&&a.every(e=>e.getBoundingClientRect().width>=4)))
     assert.ok(await el('.storyProof').evaluate(e=>e.getBoundingClientRect().bottom<(document.querySelector('.phoneBar')?.getBoundingClientRect().top||innerHeight)))
     assert.match(await el('.storyAnswer').innerText(),/\+0.025.*\+0.751/s)
     await p.evaluate(()=>{const node=document.querySelector('.yearsAction')
       node.addEventListener('click',()=>{window.started=performance.now()
         function tick(){if(document.querySelector('.storyAnswer')?.innerText.includes('0.310'))window.shown=performance.now();else requestAnimationFrame(tick)}
         requestAnimationFrame(tick)
       },{once:true})
     })
     await activate(button);await confirmed(2023)
     await p.waitForFunction(()=>window.shown)
     assert.deepEqual(calls.slice(1),['?country=CHN&year=2023'])
     console.log('history',task,await p.evaluate(()=>({frame:shown-started,confirmation:performance.getEntriesByType('resource').filter(r=>r.name.includes('year=2023')).at(-1).responseEnd-started})))
     await capture('opposite'+name)
     assert.match(await el('.originalYear').innerText(),/2024–2025.*\+0.025.*\+0.751.*2022–2023.*−0.310.*\+0.889/s)
     assert.equal(await el(chart).getAttribute('aria-label').then(x=>x.slice(0,4)),'2016')
     if(!touch)await focused(button)
     if(task==='touch'){
       await activate('.storyProof')
       await activate('#story-evidence summary')
       const text=await el('#story-evidence').innerText()
       assert.match(text,/4.98%.*4.67%.*14.673%.*15.562%.*SL.UEM.TOTL.ZS.*SL.UEM.1524.ZS.*本年减上年.*2026-12-22/s)
       await capture('proof')
       await p.evaluate(()=>scrollTo(0,0))
     }
     await activate(button);await confirmed(2025)
     assert.ok(!new URL(p.url()).searchParams.has('year'))
     assert.equal(await p.locator('.originalYear').count(),0)
     await capture('restore'+name)
     if(task==='keyboard'){
       await el(select(2025)).press('ArrowLeft');await confirmed(2024)
       await focused(select(2024))
       await el(select(2024)).press('Home');await confirmed(2016)
       await el(select(2016)).press('End');await confirmed(2025)
       assert.equal(new URL(p.url()).searchParams.get('year'),null)
     }
     if(task==='narrow'){
       await p.emulateMedia({colorScheme:'light'})
       await p.waitForFunction(()=>document.documentElement.dataset.theme==='light')
       await fit()
     }
   }else if(task==='cursor'){
     await activate(select(2020));await confirmed(2020)
     await p.reload();await confirmed(2020)
     assert.equal(await p.locator(chart).last().getAttribute('aria-label').then(x=>x.slice(0,4)),'2025')
     delay=true;await activate(select(2018));await activate(select(2021));await confirmed(2021)
     await p.waitForTimeout(290)
     assert.match(await el('.storyDate').innerText(),/2020–2021/)
     await activate('.topicTabs a[href*="growth"]');await el('.topicTabs a[aria-current][href*="growth"]').waitFor()
     await activate('.topicTabs a[href*="jobs"]');await confirmed(2021)
     assert.ok(p.url().includes('jobEnd=2025'))
     await el('.storyCountry select').selectOption('JPN')
     await el('.storyAction[href*="country=JPN"]').waitFor()
     assert.ok(!p.url().includes('jobEnd'))
     assert.match(await el('.yearsLegend').innerText(),/2012–2021/)
     assert.equal(await p.locator('#story-evidence td').count(),6)
     await p.goto(origin+'/?story=jobs&country=CHN&year=2023&jobEnd=2090&jobFollow=1')
     await confirmed(2023);assert.match(await el('.yearsLegend').innerText(),/2014–2023/)
   }else if(task==='board'||task==='fallback'){
     if(task==='board'){
       await activate(select(2024));await confirmed(2024)
       await el('.macroBoard select').selectOption('cpi_inflation')
     }
     await el(joint).scrollIntoViewIfNeeded()
     const top=await p.evaluate(()=>scrollY)
     assert.match(await el(joint).innerText(),/2023–2024/)
     await activate(joint)
     if(task==='fallback'){
       await el('.laborShares [role=alert]').waitFor()
       assert.equal(await p.locator('.shareFocus').count(),0)
       await activate('.returnToJobs');await confirmed(2025)
       await activate(joint)
     }
     await el('.shareFocus').waitFor()
     assert.match(await el('.shareFocus').innerText(),/4.67% → 4.59%.*65.83% → 64.91%.*62.756% → 61.931%/s)
     await capture('shares')
     await activate('.returnToJobs')
     await confirmed(task==='board'?2024:2025);await focused('.jointLink')
     if(task==='board')assert.equal(await el('.macroBoard select').inputValue(),'cpi_inflation')
     const restored=await p.evaluate(()=>scrollY)
     assert.ok(Math.abs(restored-top)<5,JSON.stringify({restored,top}))
   }else if(task==='plan'||task==='offers'){
     await activate('.askExamples button:visible')
     await el('.cmdExamples button').waitFor()
     if(task==='plan'){
       await activate('.cmdExamples button:nth-child(2)')
       await el('.cmdPlan .runPlan').waitFor()
       await capture('plan')
       const check=el('.cmdPlan input[type=checkbox]')
       assert.ok(await check.evaluate(e=>e.clientWidth<=24&&e.closest('label').clientHeight>=44))
       const url=async()=>el('.cmdPlan .runPlan').getAttribute('href')
       assert.match(await url(),/mp_time=calendar/)
       const action=el('.cmdPlan .runPlan')
       assert.ok(await action.evaluate(e=>{
         const box=e.getBoundingClientRect()
         return box.bottom<=Math.min(...[e.closest('.results'),e.closest('dialog')].map(n=>n.getBoundingClientRect().bottom))
       }))
       await check.check()
       assert.match(await url(),/mp_time=matched/)
       await action.tap()
       await el('.tryYear').waitFor()
       assert.match(await el('.finding41').innerText(),/1.45%.*1.32%/s)
       await capture('narrow-confirmed')
     }else{
       await activate('.cmdExamples button')
       await el('.cmdPlan a[href*="share=check"]').waitFor()
       await p.keyboard.press('Escape');await el('dialog.search').waitFor({state:'hidden'})
       await activate('.askExamples button:last-child:visible')
       await el('.cmdPlan a[href*="story=growth"]').waitFor()
       await activate('.cmdPlan a[href*="story=growth"]');await el('.topicFit').waitFor()
       assert.match(await el('.topicFit').innerText(),/0.838/)
     }
   }else if(task==='search'){
     await activate('.askExamples button:visible')
     await el('dialog.search input').waitFor()
     const field=el('dialog.search input')
     await field.fill('去掉 2016 年');await el('dialog.search .results p[role=status]').waitFor()
     assert.equal(await p.locator('dialog .cmdPlan').count(),0)
     await field.fill('中国和日本过去十年平均通胀率谁高？')
     await el('.cmdPlan a.runPlan').waitFor();await capture('ask')
     assert.match(await el('.cmdPlan a.runPlan').getAttribute('href'),/cmp_from=2016.*cmp_through=2025.*mp_goal=mean/)
     await activate('.cmdPlan a.runPlan');await el('.tryYear').waitFor()
     assert.ok(!decodeURIComponent(p.url()).includes('中国'))
     assert.ok(!calls.some(q=>decodeURIComponent(q).includes('中国')))
   }
   assert.deepEqual(errors,[])
   console.log('PASS',task,calls)
 }catch(e){await p.screenshot({path:out+'/error-'+task+'.png'});console.error('FAIL',task,p.url(),errors,e);process.exitCode=1}
 finally{await c.close()}
}
;(async()=>{const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
try{for(const task of cases)await check(b,task)}finally{await b.close()}})()
