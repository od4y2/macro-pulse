const {chromium}=require('playwright-core'),assert=require('node:assert/strict'),fs=require('node:fs')
const [port,out,...cases]=process.argv.slice(2)
const base='http://127.0.0.1:'+port+'/',j2='?story=jobs&country=CHN&year=2023&jobEnd=2025'
const tests={
 async advance({ctx,p,go,read,get,note}){
   let prior=true
   await ctx.route('**/api/labor?*',async r=>{
     const url=new URL(r.request().url())
     const param=url.searchParams
     if(!prior)return r.continue()
     if(param.get('year')==='latest')param.set('year','2024')
     const response=await r.fetch({url:url.href}),data=await response.json()
     data.latest_year=2024
     return r.fulfill({response,json:data})
   })
   await go('');await read(2024)
   await get('.yearsAction').click();await read(2023)
   assert(p.url().includes('jobEnd=2024&jobFollow=1'))
   prior=false
   await get('.yearsAction').click();await read(2025);note('synthetic last available advanced from 2024 to 2025, follow')
   await go('?story=jobs&country=CHN&year=2023&jobEnd=2024')
   await read(2023);await get('.yearsAction').click();await read(2024)
   assert.match(p.url(),/year=2024$/);note('same anchor with fixed year returns 2024')
   await go('?story=jobs&country=CHN&year=2023&jobEnd=2090&jobFollow=1')
   await read(2023);assert.match(await get('.yearsTop').innerText(),/2014–2023/);note('invalid anchor discarded')
 },

 async timing({p,go,read,get,note,ctx}){
   let fault='503'
   await ctx.route('**/api/labor?*',async r=>{
     const u=new URL(r.request().url()),y=u.searchParams.get('year')
     if(fault==='503'){fault='';return r.fulfill({status:503,json:{error:'Unavailable'}})}
     if(fault==='delay'&&['2022','2023','2018'].includes(y)&&u.searchParams.get('country')==='CHN')await new Promise(d=>setTimeout(d,340))
     if(fault==='batch'||fault==='bad'||fault==='header'){
       const res=await r.fetch(),json=await res.json(),headers=res.headers()
       if(fault==='batch')json.batch_id='wrong'
       if(fault==='header')headers['x-macropulse-batch']='wrong'
       if(fault==='bad')json.inputs=[{}]
       return r.fulfill({response:res,json,headers})
     }
     return r.continue()
   })
   await go('?story=jobs&country=CHN');await get('.retryJobs').waitFor()
   assert.equal(await p.evaluate(()=>sessionStorage.getItem('macropulse.lastStory.v1')),null)
   await get('.retryJobs').click();await read(2025);note('503 prefetch retry to latest')
   fault='delay'
   for(const y of [2023,2022,2020])await get('.matrix button[aria-label^="'+y+' "]').click()
   await read(2020);await p.waitForTimeout(380);await read(2020);note('latest wins 2023 / 2022 / 2020')
   await get('.matrix button[aria-label^="2018 "]').click()
   await get('.storyCountry select').selectOption('GBR')
   await read(2018,'GBR');await p.waitForTimeout(380);await read(2018,'GBR')
   note('country wins delayed response')
   for(const reason of ['batch','bad','header']){
     const y=+(await get('.laborFigureRange').inputValue())
     fault=reason;await get('.yearButtons button').click();await get('.retryJobs').waitFor()
     assert.equal(await p.locator('.storyAction,.storyAnswer,.studySave').count(),0)
     assert.ok(await get('.storyMeta button').isDisabled())
     assert.ok((await p.evaluate(()=>sessionStorage.getItem('macropulse.lastStory.v1'))).includes('year='+y))
     assert.match(await get('.storyPlot').innerText(),new RegExp('GBR.*'+y))
     fault='';await get('.retryJobs').click();await read(y-1,'GBR');note('adjacent confirmation '+reason+' rejected and retried')
   }
 },
 async route({p,go,read,get,note}){
   await go(j2);await read(2023)
   assert.match(await get('.originalYear').innerText(),/窗口末年对照/)
   await get('.yearsAction').press('Enter');await read(2025);assert.ok(p.url().endsWith('year=2025'))
   await p.goBack();await read(2023);await p.goForward();await read(2025);note('fixed restore and Back/Forward')
   await go('?story=jobs&country=CHN&year=2023');await read(2023)
   assert.match(await get('.yearsTop').innerText(),/2014–2023/)
   assert.ok(!/2024/.test(await get('.jobsContext:visible').innerText()))
   await get('.storyWindow a').click();await read(2025)
   await get('.storyCountry select').selectOption('GBR');await read(2025,'GBR')
   const rows=()=>get('.storyAnswer').innerText()
   assert.match(await rows(),/4.361%.*4.746%.*0.385.*14.316%.*14.647%.*0.331/s)
   await get('.yearsAction').click();await read(2021,'GBR')
   assert.match(await rows(),/4.472%.*4.864%.*0.392.*13.365%.*12.891%.*0.474/s)
   await get('.storyMeta button').click();const href=await p.evaluate(()=>navigator.clipboard.readText())
   assert.equal(href,p.url());await p.reload();await read(2021,'GBR')
   await get('.topicTabs a[href*="prices"]').click()
   await get('.topicTabs a[href*="prices"][aria-current]').waitFor()
   await get('.topicTabs a[href*="jobs"]').click();await read(2021,'GBR')
   assert.equal(p.url(),href)
   await get('.yearsAction').click();await read(2025,'GBR')
   await get('.storyCountry select').selectOption('CHN');await read(2025)
   assert.match(await get('.yearsPanel').innerText(),/2023/);note('historical cutoff then latest, GBR both pairs, copy reload tab and restore, China')
 },
 async prefs({p,get,go,read,note}){
   await go('?story=jobs&country=CHN&year=2020');await read(2020)
   await go('');await read(2020)
   await get('.startPref input').check();await go('');await get('.labMenu').waitFor()
   await go(j2);await read(2023);note('root remembers 2020, lab preference then explicit link')
   await p.evaluate(()=>{Storage.prototype.setItem=()=>{throw Error('denied')}})
   await get('.yearsAction').click();await read(2025)
   await p.emulateMedia({colorScheme:'dark'});await p.waitForFunction(()=>document.documentElement.dataset.theme==='dark')
   await get('.matrix button[aria-pressed=true]').press('ArrowLeft');await read(2024);note('write denied, system theme and selection')
 }
}
;(async()=>{
 const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
 try{for(const key of cases){
   const ctx=await b.newContext({viewport:{width:1440,height:900},locale:'zh-CN',colorScheme:'light',permissions:['clipboard-read','clipboard-write'],serviceWorkers:'block'})
   const p=await ctx.newPage(),log=[],calls=[],errors=[]
   p.setDefaultTimeout(4600)
   const get=s=>p.locator(s).first()
   const go=q=>p.goto(base+q)
   const read=(year,iso='CHN')=>get('.storyAction[href*="laborYear='+year+'"][href*="country='+iso+'"]').waitFor()
   const note=msg=>log.push([msg,p.url()])
   p.on('pageerror',e=>errors.push(e.message))
   await ctx.route('**/*',r=>{const u=r.request().url();if(!u.startsWith(base))return r.abort();if(u.includes('/api/'))calls.push(u.slice(base.length));return r.continue()})
   try{await tests[key]({ctx,p,go,read,get,note});assert.deepEqual(errors,[]);console.log('PASS',key)}
   catch(e){console.error('FAIL',key,e);await p.screenshot({path:out+'/'+key+'-error.png'});process.exitCode=1}
   finally{fs.writeFileSync(out+'/'+key+'.json',JSON.stringify({key,log,calls,errors,version:b.version()},null,1));await ctx.close()}
 }}finally{await b.close()}
})()
