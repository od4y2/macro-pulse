const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const expectDirection=require('./direction.cjs')
const url='http://127.0.0.1:'+Number(process.argv[2])+'/'
const out=process.argv[3]
async function run(browser){
 for(const width of [320,390,1024,1440]){
   const en=width===320||width===1024
   const p=await browser.newPage({viewport:{width,height:width>900?900:844},reducedMotion:'reduce',serviceWorkers:'block'})
   p.setDefaultTimeout(10000)
   const errors=[]
   p.on('pageerror',e=>errors.push(e.message))
   await p.route('**/*',route=>route.request().url().startsWith(url)?route.continue():route.abort())
   if(en)await p.addInitScript(()=>{localStorage.setItem('macropulse.locale.v1','en');localStorage.setItem('macropulse.theme.v1','dark')})
   const at=s=>p.locator(s)
   async function widthCheck(){
     await p.evaluate(()=>document.fonts.ready)
     assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth),width)
     assert.deepEqual(await p.evaluate(()=>[...document.querySelectorAll('.storySheet button,.guideResult button,.guideResult summary,.storyCopy h1,.laborFigureCaption,.readingGrid,.storyEvidence')].filter(n=>n.clientWidth&&n.scrollWidth>n.clientWidth+3).map(n=>n.className)),[])
   }
   await p.goto(url+'?story=jobs&country=JPN&year=2022')
   await at('.storyEvidence').waitFor()
   await widthCheck()
   if(width<=390)assert.ok((await at('.storyPlot').boundingBox()).y<(await at('.storyAnswer').boundingBox()).y)
   assert.equal(await at('.laborFigure [role=img][aria-label*="2022"]').count(),2)
   await at('.storyAction').press('Enter')
   await at('.guideResult table').first().waitFor()
   await widthCheck()
   assert.equal(await at('.labInputs select').inputValue(),'JPN')
   assert.equal(await at('.labInputs input').inputValue(),'2022')
   assert.equal(await at('.labFigure').isVisible(),false)
   await at('.laborSource summary').press('Enter')
   assert.equal(await at('.guideInputs > div').count(),4)
   await widthCheck()
   await at('.storyChartReview summary').press('Enter')
   await at('.labFigure').waitFor()
   await widthCheck()
   await p.goBack()
   await at('.storyEvidence').waitFor()
   assert.equal(await at('.storyPlace select').inputValue(),'JPN')
   await p.goto(url)
   await at('.storyEvidence').waitFor()
   const moves=at('.laborFigureChange')
   for(let i=0;i<2;i++){
     const value=await moves.nth(i).innerText()
     const direction=value.includes('↑')?'up':value.includes('↓')?'down':'unchanged'
     await expectDirection(moves.nth(i),direction)
     await expectDirection(at('.storyAnswer strong').nth(i),direction)
   }
   for(const move of await at('.markets .change:visible,.marketRow .change').all()){
     const text=await move.innerText()
     await expectDirection(move,text.startsWith('+')?'up':text.startsWith('−')?'down':'unchanged')
   }
   if(out&&[390,1440].includes(width)){
     fs.mkdirSync(out,{recursive:true})
     await p.screenshot({path:out+'/A-'+width+'.png'})
   }
   await p.goto(url+'?page=research&guide=1&factors=1&country=CHN&start=1992&end=2025')
   await at('.factorResultsPlot').waitFor()
   await widthCheck()
   const top=(await at('.factorResultsPlot').boundingBox()).y
   assert.ok(top<(width>=1440?400:width<=390?680:520),'plot starts at '+top+'px at '+width)
   if(await at('.batchTools button[aria-label*="snapshot"],.batchTools button[aria-label*="冻结"]').count()){
     assert.equal(await at('footer .batchTools').count(),1)
     assert.equal(await at('.catalogBar').count(),0)
   }
   if(out)await p.screenshot({path:out+'/factors-'+width+'.png'})
   console.log(width,'first plot starts at',top)
   assert.deepEqual(errors,[])
   await p.close()
 }
 console.log('Four widths, keyboard evidence, exact year, chart text, language, dark and reduced motion OK')
}
;(async()=>{const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
try{await run(b)}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1})
