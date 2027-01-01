// Synthetic boundary cases only. All edits stay inside a new isolated Chrome
// context. The public catalogue and the labor response use the same inputs.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict'),fs=require('node:fs')
const [port,path,...wanted]=process.argv.slice(2)
assert(+port>=5460&&+port<65536&&path)
const base='http://127.0.0.1:'+port+'/'
fs.mkdirSync(path,{recursive:true})
const cases={
  equalUp:[[1,1],/均上升，幅度相同/],equalDown:[[-1,-1],/均下降，幅度相同/],
  totalFlat:[[0,1],/总体失业率持平，青年失业率上升/],youthFlat:[[-1,0],/青年失业率持平，总体失业率下降/],
  zeroWindow:[[0,0],/均持平/],flat:[[0,0],/均持平/],tiny:[[-.00001,.00001],/总体失业率下降，青年失业率却上升/],
  cross:[[2,-1],/总体失业率上升，青年失业率却下降/],
  multi:[[1,2],/均上升/],missing:[null,/无法比较/],conflict:[null,/无法比较/],
  source:[null,/无法比较/],vintage:[null,/无法比较/],empty:[null,/无法比较/],
  noHistory:[[1,2],/均上升/],reversed:[[1,2],/均上升/],disagree:[[1,2],/均上升/],
}
const round=n=>Math.round(n*100000)/100000
function fixtures(key,move){
 const years={},steps={}
 let h=5,y=key==='cross'?6:13
 for(let i=2000;i<=2040;i++){
   let [dh,dy]=key==='zeroWindow'?[0,0]:(i===2025&&move)||[1,1]
   if(key==='multi'){
     if([2018,2021].includes(i))dy=-1
     if(i===2020)dy=0
   }
   h=round(h+dh);y=round(y+dy)
   years[i]=[h,y]
   if(key==='multi'&&i===2015||!move&&i===2025)years[i][1]=null
   if(key==='empty')years[i]=[null,null]
   steps[i]=[i,dh,dy]
 }
 function patch(d){
   if(d.economies){
     for(const card of d.economies.find(e=>e.iso==='CHN').cards){
       const k=['unemployment_rate','youth_unemployment_rate'].indexOf(card.indicator_id)
       if(k<0)continue
       for(const r of [...card.points,card.latest])if(r&&years[r.period.slice(0,4)]){
         const value=years[r.period.slice(0,4)][k]
         if(value===null&&r===card.latest)continue
         r.value=value
         r.display=r.value_display=String(value)
         r.evidence_label='synthetic'
       }
     }
     return d
   }
   const t=d.year
   delete d.insights;delete d.shareChecks;delete d.adjacent
   const reason=['source','vintage','conflict'].includes(key)?key:'missing'
   for(const r of d.levels){
     const a=years[r[0]]
     if(!a||r[0]>2025)continue
     for(let j=1;j<=2;j++)r[j]=a[j-1]===null?reason:[a[j-1],...r[j].slice(1,4),'synthetic']
   }
   d.timeline=d.timeline.map(r=>{
     const i=r[0]
     if(i>2025)return r
     return [...years[i-1],...years[i]].includes(null)?[i,reason]:steps[i]
   })
   const inputs=d.inputs
   const vals=[years[t-1][0],years[t][0],years[t-1][1],years[t][1]]
   const [a,b,c,e]=vals
   for(const [i,v] of inputs.entries()){v.value=vals[i];v.evidence_label='synthetic'}
   if(vals.includes(null)){
     d.available_inputs=inputs.filter(r=>r.value!==null)
     d.issues=inputs.filter(r=>r.value===null).map(({period,indicator_id})=>({period,indicator_id,reason}))
     for(const k of ['inputs','changes','direction','gaps'])delete d[k]
     d.latest_year=key==='empty'?null:2024
   }else{
     const [,headline,youth]=steps[t]
     d.changes={headline,youth,gap:round(youth-headline)}
     d.direction=!headline||!youth?'flat':headline*youth<0?'opposite':'same'
     d.gaps=[round(c-a),round(e-b)]
   }
   if(key==='noHistory')delete d.timeline
   if(key==='reversed')d.timeline.reverse()
   if(key==='disagree')d.timeline[9][2]=5
   return d
 }
 return {years,steps,patch}
}
const number=v=>Math.abs(v)>0&&Math.abs(v)<.001?String(Math.abs(v)):Math.abs(v).toFixed(3)
async function run(browser,key){
 const [move,title]=cases[key]
 const {patch,years,steps}=fixtures(key,move)
 const width=key==='tiny'?320:390,height=width===390?844:680
 const ctx=await browser.newContext({viewport:{width,height},locale:'zh-CN',isMobile:true,hasTouch:true,serviceWorkers:'block',colorScheme:'dark'})
 const p=await ctx.newPage()
 p.setDefaultTimeout(6000)
 const errors=[],calls=[]
 p.on('pageerror',e=>errors.push(e.message))
 await p.route('**/*',async r=>{
   const url=r.request().url()
   if(!url.startsWith(base)||r.request().method()!=='GET'){errors.push('Unexpected outbound request');return r.abort()}
   if(!/\/api\/(overview|labor)\?/.test(url))return r.continue()
   calls.push(url)
   const response=await r.fetch()
   const d=await response.json()
   return r.fulfill({json:patch(d),headers:{'X-MacroPulse-Batch':d.batch_id}})
 })
 const read=async y=>p.waitForFunction(y=>document.querySelector('.storyAction')?.href.includes('laborYear='+y)
    &&!document.querySelector('.storyMeta button')?.disabled,y)
 const state=async()=>p.evaluate(()=>({
   heading:document.querySelector('.storyFinding h1')?.textContent,
   table:[...document.querySelectorAll('.jobRow')].slice(1).map(r=>[...r.children].map(x=>x.innerText)),
   screenNames:[...document.querySelectorAll('.jobRow strong')].map(x=>x.ariaLabel),
   raw:[...document.querySelectorAll('.storyEvidence tbody td')].map(el=>el.innerText),
   history:document.querySelector('.yearsPanel')?.innerText,
   names:[...document.querySelectorAll('.matrix button')].map(x=>x.ariaLabel),
   selected:document.querySelector('.matrix button[aria-pressed=true]')?.ariaLabel,
   gap:document.querySelector('.gapNote')?.innerText,errors:document.querySelector('.storyPlot [role=alert]')?.innerText,
   levels:[...document.querySelectorAll('.laborFigureValue')].map(x=>x.innerText),
   width:document.documentElement.scrollWidth,
   scripts:[...document.scripts].map(s=>s.src).filter(Boolean)
 }))
 const stepsSeen=[]
 try{
   await p.goto(base+'?story=jobs&country=CHN&year=2025')
   if(move)await read(2025)
   else await p.locator('.storyPlot [role=alert]').waitFor()
   const s=await state()
   stepsSeen.push(s)
   assert.match(s.heading,title)
   assert.doesNotMatch(await p.locator('article.storySheet').evaluate(e=>e.outerHTML),/NaN|Infinity|∞/)
   if(key==='zeroWindow'||key==='empty'){
     assert.equal(await p.locator('.magnitude').getAttribute('data-extent'),key==='empty'?'empty':'zero')
     assert.equal(await p.locator('.magnitude i[data-flat]').count(),key==='empty'?0:20)
     assert.equal(s.names.length,10)
   }
   if(move){
     const vals=[years[2024][0],years[2025][0],years[2024][1],years[2025][1]]
     assert.deepEqual(s.raw.map(v=>parseFloat(v)),vals)
     assert.deepEqual(s.levels.map(v=>parseFloat(v)),vals)
     assert.deepEqual(s.table.flatMap(r=>r.slice(1,3).map(v=>parseFloat(v))),vals)
     for(const [i,n] of move.entries()){
       assert.ok(s.table[i].at(-1).includes(n?(n>0?'↑ ':'↓ ')+number(n):'持平'))
       assert.ok(s.screenNames[i].includes(n?(n>0?'上升 ':'下降 ')+number(n):'持平'))
     }
     if(key==='cross'){assert.match(s.gap,/1\.000 → [-−]2\.000/);assert.doesNotMatch(s.gap,/扩大|缩小/)}
     if(['noHistory','reversed','disagree'].includes(key)){
       assert.match(s.history,/缺少可核实/);assert.equal(s.names.length,0)
     }else{
       assert.equal(s.names.length,10)
       for(const n of move)assert.ok(s.selected.includes(number(n)))
       if(key==='equalUp'){assert.match(s.history,/10 次同向.*0 反向/s);assert.equal(await p.locator('.yearsAction').count(),0)}
       if(key==='multi'){
         assert.match(s.history,/9 次可比.*6 次同向.*1 含持平.*2 反向.*1 不可比/s)
         for(const year of [2018,2021]){
           await p.locator('.yearsAction').filter({hasText:'看 '+year}).tap()
           await read(year)
           const active=await state();stepsSeen.push(active)
           assert.match(active.heading,/总体失业率上升，青年失业率却下降/)
           assert.ok(active.selected.includes(year+'')&&active.selected.includes('反向'))
         }
       }
     }
   }else{
     assert.equal(s.table.length,0)
     assert.equal(s.levels.length,0)
     assert.ok(await p.locator('.retryJobs').isVisible())
     assert.match(s.errors,({source:/source/,vintage:/归档版本不一致/,conflict:/记录冲突/})[key]??/缺少年度观测/)
     if(key==='empty'){assert.match(s.history,/无可比/);assert.equal(s.raw.length,0)}
     else assert.equal(s.raw.filter(v=>v.includes('%')).length,3)
   }
   assert.ok(s.width<=width+1,'whole page overflow')
   assert.deepEqual(errors,[])
   console.log('PASS',key,s.heading,s.gap??s.errors)
 }finally{
   if(!stepsSeen.length)stepsSeen.push(await state())
   const report={key,synthetic:true,width,height,browser:browser.version(),calls,errors,years,steps,stepsSeen}
   fs.writeFileSync(path+'/'+key+'.json',JSON.stringify(report,null,1))
   await p.screenshot({path:path+'/'+key+'.png'})
   await ctx.close()
 }
}
;(async()=>{
 const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
 try{
   for(const k of wanted.length?wanted:Object.keys(cases)){
     try{await run(browser,k)}catch(e){console.error('FAIL',k,e);process.exitCode=1}
   }
 }finally{await browser.close()}
})()
