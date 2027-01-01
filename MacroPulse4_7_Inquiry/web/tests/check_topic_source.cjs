// T08. Annual overview route is distinct from #topic-pair and the employment trend link.
const {chromium}=require('playwright-core'),fs=require('node:fs'),assert=require('node:assert/strict')
const [port,out]=process.argv.slice(2)
assert(+port>=5460&&out&&!fs.existsSync(out))
const origin='http://127.0.0.1:'+port+'/'
const url=origin+'?story=rates&country=CHN&year=2023&topicEnd=2024&topicMode=1'
const state={port,viewport:{width:390,height:844},passed:false,errors:[]}
fs.mkdirSync(out,{recursive:true})
;(async()=>{
 const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
 try{
 state.browser=b.version()
 const c=await b.newContext({viewport:state.viewport,isMobile:true,hasTouch:true,locale:'zh-CN',colorScheme:'light',reducedMotion:'reduce',serviceWorkers:'block'})
 const p=await c.newPage()
 p.setDefaultTimeout(5500)
 p.on('pageerror',e=>state.errors.push(e.message))
 await p.route('**/*',route=>{
  const req=route.request()
  if(req.url().startsWith(origin)&&req.method()==='GET')return route.continue()
  state.errors.push('unexpected request');return route.abort()
 })
 await p.goto(url)
 const source=p.locator('#topic-source')
 await source.waitFor()
 await p.evaluate(async()=>{await document.fonts.ready;document.getElementById('topic-source').scrollIntoView({block:'center'})})
 const record=()=>p.evaluate(()=>{
  const e=document.getElementById('topic-source'),r=e.getBoundingClientRect()
  return {query:Object.fromEntries(new URLSearchParams(location.search)),title:document.querySelector('.topicStudy h1').textContent,mode:document.querySelector('.topicMode [aria-pressed=true]').innerText,focus:document.activeElement.id,y:scrollY,top:r.top,hit:e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}
 })
 state.before=await record()
 await source.tap()
 await p.locator('.dateBand').waitFor()
 state.route=Object.fromEntries(new URL(p.url()).searchParams)
 state.bounds=await p.locator('.dateBounds select').evaluateAll(els=>els.map(e=>e.value))
 await p.screenshot({path:out+'/source.png'})
 await p.goBack()
 await p.locator('#topic-source:focus').waitFor()
 state.after=await record()
 await p.screenshot({path:out+'/back.png'})
 assert.equal(state.route.metric,'policy_rate_international')
 assert.equal(state.route.country,'CHN')
 assert.deepEqual(state.route.opt_interval.split(','),['2022-12-01','2023-12-01'])
 assert.match(state.bounds[0],/2022-12-01/)
 assert.match(state.bounds.at(-1),/2023-12-01/)
 for(const k of ['query','title','mode','hit'])assert.deepEqual(state.after[k],state.before[k])
 assert(state.after.hit&&Math.abs(state.after.y-state.before.y)<=4)
 assert.deepEqual(state.errors,[])
 state.passed=true
 }catch(e){state.failure=e.message;throw e}
 finally{await b.close();fs.writeFileSync(out+'/return.json',JSON.stringify(state,null,2))}
})().catch(e=>{console.error(e);process.exitCode=1})
