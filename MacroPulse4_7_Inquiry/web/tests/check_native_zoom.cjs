const {chromium}=require('playwright-core'),assert=require('node:assert/strict'),fs=require('node:fs')
const [port,out]=process.argv.slice(2)
assert(+port>=5460&&out)
const url='http://127.0.0.1:'+port+'/'
const file=out+'/native'
;(async()=>{
const ctx=await chromium.launchPersistentContext('',{channel:'chrome',serviceWorkers:'block',viewport:null,reducedMotion:"reduce",colorScheme:'light',args:['--disable-background-networking','--window-size=1440,900']})
try{
const p=ctx.pages()[0]
p.setDefaultTimeout(5000)
await p.goto('chrome://settings/appearance')
const zoom=async z=>p.evaluate(async z=>{
 if(z)await chrome.settingsPrivate.setDefaultZoom(z)
 return new Promise(resolve=>chrome.settingsPrivate.getDefaultZoom(resolve))
},z)
const q=await ctx.newPage()
q.setDefaultTimeout(5500)
await q.route('**/*',r=>r.request().url().startsWith(url)?r.continue():r.abort())
await q.addInitScript(()=>localStorage.setItem('macropulse.locale.v1','en'))
await q.goto(url+'?story=jobs&country=CHN')
await q.locator('#study-ask[data-ask]').waitFor()
await q.locator('.storyCountry select').selectOption('GBR')
await q.locator('.storyAction[href*="country=GBR"]').waitFor()
const size=()=>q.evaluate(()=>({dpr:devicePixelRatio,width:innerWidth,height:innerHeight,outerWidth,outerHeight,scale:visualViewport.scale,scrollWidth:document.documentElement.scrollWidth}))
const before=await size(),normal=await zoom()
console.log({normal,before})
const actual=await zoom(2)
await q.bringToFront()
await q.waitForFunction(d=>devicePixelRatio===d*2,before.dpr)
const after=await size()
console.log({actual,after})
assert.equal(actual,2)
assert(Math.abs(after.width*2-before.width)<3&&after.scrollWidth===after.width)
await q.evaluate(()=>document.fonts.ready)
const session=await ctx.newCDPSession(q),events=[]
async function capture(key){
 const report=await q.evaluate(()=>{
 const el=document.activeElement,r=el.getBoundingClientRect(),hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)
 const boxes=['.storyPlace','.storyFinding h1','.storyProof','.yearsAction','.matrix','.magnitude','.yearButtons','.jobRow','.yearsTop','.storyMeta','.jobTools','.yearsPlot'].flatMap(s=>Array.from(document.querySelectorAll(s),e=>({name:s,rect:e.getBoundingClientRect().toJSON(),overflow:e.scrollWidth-e.clientWidth})))
 return {scrollY,focus:el.outerHTML.slice(0,180),visible:!!hit&&el.contains(hit),width:document.documentElement.scrollWidth,boxes}
 })
 events.push({key,...report})
 await q.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
 const photo=Buffer.from((await session.send('Page.captureScreenshot',{format:'png'})).data,'base64')
 assert(photo.readUInt32BE(16)===before.width&&Math.abs(photo.readUInt32BE(20)-before.height)<=1,'full physical viewport')
 fs.writeFileSync(file+'-'+key+'.png',photo)
 if(process.argv[4]==='photo')return
 fs.writeFileSync(file+'.json',JSON.stringify({browser:ctx.browser()?.version(),port,normal,before,actual,after,events},null,2))
 assert(report.width<=after.width&&report.visible&&report.boxes.every(b=>b.overflow<=2))
}
await q.locator('.storyCountry select').focus()
if(!process.argv.includes('tail'))await capture('country')
await q.locator('.yearsAction').first().press('Tab')
if(!process.argv.includes('tail'))await capture('chart')
await q.locator('#study-ask').press('Enter')
await q.locator('dialog.search input').first().fill('Why did unemployment rise for young people but fall overall in China in 2023?')
await q.locator('.inquiryNumbers').waitFor()
if(!process.argv.includes('tail'))await capture('question')
await q.locator('.inquiryLinks a').first().press('Enter')
await q.locator('[data-mode=gap]').press('Enter')
await q.locator('#cross-DEU').press('Enter')
await q.locator('.crossProof .panelHead button:focus').waitFor()
await capture('proof')
await q.keyboard.press('Escape')
await q.locator('#cross-DEU:focus').waitFor()
await capture('return')
}finally{await ctx.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
