const {chromium}=require('playwright-core'),fs=require('node:fs'),assert=require('node:assert/strict')
const [port,out,...cases]=process.argv.slice(2),base='http://127.0.0.1:'+port+'/'
const chart='?story=jobs&country=CHN&year=2023&jobEnd=2025&jobFollow=1'
const ask='为什么2023年中国青年失业率升了，总体却降了？'
fs.mkdirSync(out,{recursive:true})
assert(cases.length)
async function run(b,key){
 const ctx=await b.newContext({viewport:{width:390,height:844},colorScheme:'light',locale:'zh-CN',hasTouch:true,isMobile:true,serviceWorkers:'block',reducedMotion:'reduce'})
 const p=await ctx.newPage(),g=s=>p.locator(s).first(),log=[],errors=[],calls=[]
 p.setDefaultTimeout(6200)
 p.on('pageerror',e=>errors.push(e.message))
 await ctx.route('**/*',r=>{let req=r.request(),url=req.url();if(url.startsWith('blob:'))return r.continue();if(!url.startsWith(base)||req.method()!=='GET'||decodeURIComponent(url).includes(ask)){errors.push('external or non-public');return r.abort()}if(url.includes('/api/'))calls.push(url.slice(base.length));return r.continue()})
 async function shot(name,selector,full=false){
  await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))
  const read=await p.evaluate(s=>({url:location.search,scrollY,focus:document.activeElement.id||document.activeElement.className,read:document.querySelector(s)?.innerText,width:document.documentElement.scrollWidth,bars:document.querySelector('.magnitude')?.getBoundingClientRect().bottom,bar:document.querySelector('.phoneBar')?.getBoundingClientRect().top}),selector)
  log.push({name,...read})
  await p.screenshot({path:out+'/'+name+'.png',fullPage:full})
  assert(read.width<=390)
  return read
 }
 try{
 if(key==='empty'){
  await p.goto(base+'?story=jobs&country=CHN&year=1991')
  await g('.jobCsv').waitFor()
  const s=await shot('empty','.storySheet',true)
  assert.doesNotMatch(await g('.storySheet').evaluate(e=>e.outerHTML),/NaN|Infinity|∞/)
  assert.equal(await p.locator('.magnitude[data-extent=empty] button').count(),10)
  assert.equal(await p.locator('.magnitude i').count(),0)
  assert.match(s.read,/1982–1991/);assert.match(s.read,/缺少年度观测/)
  const down=p.waitForEvent('download');await g('.jobCsv').tap()
  const f=out+'/1991.csv';await (await down).saveAs(f)
  const csv=fs.readFileSync(f,'utf8')
  assert.doesNotMatch(csv,/NaN|Infinity|∞/)
  assert.equal(csv.split('\r\n').length,11)
  assert.match(csv,/"1991","","[\d.]+","","[\d.]+","","","","","missing"/)
  await g('.recoverYear').tap(); await g('.storyAction').waitFor()
  await shot('recovered','.yearsPanel')
  assert.equal(await g('.yearButtons').innerText().then(s=>s.includes('1992')),true)
 }else if(key==='trust'){
  await p.goto(base); await g('.storyAction').waitFor()
  const s=await shot('home','.storySheet')
  assert.match(s.read,/本批最新/);assert.match(s.read,/读取 2026-12-22/);assert.match(s.read,/2026年11月|2026 年 11 月|2026-11|2026\.11/)
  assert(s.bars<=s.bar)
  await g('.magnitude button[aria-label^="2021"]').tap()
  await g('.storyAction[href*="laborYear=2021"]').waitFor()
  assert.match((await shot('year2021','.storyFinding')).read,/总体降幅更大[\s\S]+0.450[\s\S]+0.246[\s\S]+0.204/)
  await g('.magnitude button[aria-label^="2023"]').tap()
  await g('.storyAction[href*="laborYear=2023"]').waitFor()
  assert.match((await shot('year2023','.storySheet',true)).read,/下降[\s\S]+青年失业率却上升[\s\S]+0.889[\s\S]+1.199/)
  assert.match(await g('.yearGroups').innerText(),/9\/10[\s\S]+8\/9/)
 }else if(key==='ask'){
  await p.goto(base+chart);await g('#study-ask[data-ask]').tap()
  const input=g('dialog.search input');await input.fill(ask);await g('.inquiry strong').waitFor()
  const s=await shot('W01','.inquiry')
  assert.match(s.read,/中国[\s\S]*4.980%[\s\S]+4.670%[\s\S]+14.673%[\s\S]+15.562%/)
  await g('.inquiryProof summary').tap()
  assert.match((await shot('input-values','.inquiry')).read,/SL.UEM.1524.ZS[\s\S]+2026-09-10/)
  await g('.askNext').tap();await input.fill('那2021年也是这样吗？')
  await p.waitForFunction(()=>document.querySelector('.inquiry strong')?.textContent.includes('2021'))
  assert.match((await shot('W02','.inquiry')).read,/均下降，总体降幅更大/)
  await p.keyboard.press('Escape');await g('dialog.search').waitFor({state:'hidden'})
  assert.equal(p.url(),base+chart)
  assert.equal((await shot('restored','.storyFinding')).focus,'study-ask')
 }else throw Error(key)
 assert.deepEqual(errors,[])
 console.log('PASS',key)
 }finally{
 fs.writeFileSync(out+'/'+key+'.json',JSON.stringify({key,version:b.version(),port,log,errors,calls},null,2));await ctx.close()
 }
}
;(async()=>{const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']});try{for(const key of cases)try{await run(b,key)}catch(e){console.error('FAIL',key,e);process.exitCode=1}}finally{await b.close()}})()
