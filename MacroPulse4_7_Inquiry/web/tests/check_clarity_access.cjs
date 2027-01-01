const {chromium}=require('playwright-core'),assert=require('node:assert/strict'),fs=require('node:fs')
const [port,out,source,...cases]=process.argv.slice(2)
assert(+port>=5460&&cases.length)
const data=JSON.parse(fs.readFileSync(source,'utf8').slice('const data='.length)).CHN
const base='http://127.0.0.1:'+port+'/'
fs.mkdirSync(out,{recursive:true})
async function run(b,task){
 const touch=task==='touch'||task==='small',width=task==='small'?320:task==='zoom'?720:touch?390:1440,height=width===320?680:width===720?450:touch?844:900
 const context=await b.newContext({viewport:{width,height},hasTouch:touch,isMobile:touch,serviceWorkers:'block',reducedMotion:'reduce',colorScheme:touch?'dark':'light',deviceScaleFactor:task==='zoom'?2:1})
 const p=await context.newPage(),f=out+'/'+task,events=[],errors=[]
 const get=s=>p.locator(s).first(),key=k=>p.keyboard.press(k)
 const activate=async s=>touch?get(s).tap():get(s).press('Enter')
 const step=async label=>{
  await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))
  const item=await p.evaluate(label=>{
    const el=document.activeElement
    const box=el.getBoundingClientRect()
    const hit=document.elementFromPoint(box.x+box.width/2,box.y+Math.min(box.height/2,25))
    const rect=s=>document.querySelector(s)?.getBoundingClientRect().toJSON()
    return {label,focus:[el.tagName,el.className,el.getAttribute('aria-label')],visible:!!hit&&el.contains(hit),viewport:innerWidth,overflow:document.documentElement.scrollWidth-innerWidth,scroll:scrollY,
     controls:rect('.storyPlace'),header:rect('.storyFinding h1'),proof:rect('.storyProof'),button:rect('.yearsAction'),matrix:rect('.matrix'),bars:rect('.magnitude'),current:rect('.matrix [aria-pressed=true]'),bar:rect('.phoneBar'),scale:rect('.laborFigureRange'),evidence:rect('#story-evidence')}
  },label)
  events.push(item);assert(item.overflow<=1,'overflow '+label)
  return item
 }
 const ready=async y=>{await get('.storyAction[href*="laborYear='+y+'"]').waitFor();await get('.matrix [aria-pressed=true][aria-label^="'+y+' "]').waitFor()}
 const check=async y=>{
  await ready(y)
  const v=data[y],n=await p.locator('.storyAnswer .jobRow:not(:first-child) span').allTextContents()
  assert.deepEqual(n.map(s=>parseFloat(s)),v.slice(0,4))
  const numbers=await p.locator('.laborFigureValue').allTextContents()
  assert.deepEqual(numbers.map(s=>parseFloat(s)),v.slice(0,4))
  const changes=await p.locator('.storyAnswer .jobRow strong').allTextContents()
  assert.deepEqual(changes,v.slice(4,6).map(x=>(x<0?'↓ ':'↑ ')+Math.abs(x).toFixed(3)))
  assert((await get('.storyFinding h1').innerText()).includes(String(y)))
  const legend=await get('.yearsLegend').innerText()
  assert(/10/.test(legend)&&/9/.test(legend)&&legend.includes('2023'))
  return step(String(y))
 }
 p.setDefaultTimeout(4200)
 await p.route('**/*',async r=>{const u=r.request().url();if(!u.startsWith(base)||r.request().method()!=='GET')return r.abort()
  if(task==='touch'&&u.includes('year=2020'))await new Promise(r=>setTimeout(r,190))
  return r.continue()})
 if(task==='small'||task==='zoom')await p.addInitScript(()=>localStorage.setItem('macropulse.locale.v1','en'))
 p.on('pageerror',e=>errors.push(e.message))
 try{
  await p.goto(base);await ready(2025)
  if(task==='keyboard'&&!process.env.MP_FOCUS){
   await key('Control+k');await get('dialog.search').waitFor();await key('Escape');await get('dialog.search').waitFor({state:'hidden'})
   await activate('.languageSwitch [lang=en]');await p.waitForFunction(()=>document.documentElement.lang==='en')
   await activate('.themeSwitch');await p.waitForFunction(()=>document.documentElement.dataset.theme==='dark')
   await activate('.themeAuto');await p.waitForFunction(()=>document.documentElement.dataset.theme==='light')
  }
  if(task==='zoom'){
   const session=await context.newCDPSession(p)
   await session.send('Page.setFontSizes',{fontSizes:{standard:24}})
   await get('.storyCountry select').selectOption('GBR')
   await get('.storyAction[href*="country=GBR"]').waitFor()
   const status=await step('200% equivalent layout / 24px default / UK')
   await p.screenshot({path:f+'.png'})
   const widths=await p.locator('.yearButtons,.jobRow,.yearsTop,.storyMeta,.jobTools,.storyPlace,.yearsPlot').evaluateAll(els=>els.map(el=>el.scrollWidth-el.clientWidth))
   assert(widths.every(n=>n<=2),widths.join())
   return
  }
  const first=await check(2025)
  if(!process.env.MP_FOCUS&&(task==='keyboard'||task==='touch')){
   const rows=await p.locator('.yearsPlot button').evaluateAll(items=>items.map(e=>({year:e.firstElementChild.textContent,label:e.getAttribute('aria-label'),rect:e.getBoundingClientRect().toJSON(),split:e.hasAttribute('data-split'),directions:[...e.children].slice(1,3).map(x=>x.textContent),bars:[...e.querySelectorAll('i')].map(i=>[i.parentElement.clientHeight,i.getBoundingClientRect().width,i.getBoundingClientRect().height,i.style.top,i.style.bottom])})))
   const scale=Number((await get('.magnitude .yLabels span').innerText()).slice(1))
   fs.writeFileSync(f+'-rows.json',JSON.stringify({rows,scale},null,1))
   fs.writeFileSync(f+'-aria.txt',await p.locator('.feature').ariaSnapshot())
   assert(rows.length===20&&scale>0)
   for(const [i,r] of rows.entries()){
     const y=2016+i%10
     assert(+r.year===y&&r.rect.width>=40&&r.rect.height>=44)
     assert.equal(r.split,y===2023)
     const v=data[y].slice(4,6)
     for(const [j,n] of v.entries()){
       assert(r.label.includes((n<0?'−':'+')+Math.abs(n).toFixed(3)),r.label)
       if(i<10)assert.equal(r.directions[j],n>0?'↑':'↓')
       else{
         const [h,w,rise,a,z]=r.bars[j]
         assert(w>=4&&Math.abs(rise-Math.abs(n)*h/(2*scale))<.05&&(n>0?z:a)==='50%')
       }
     }
   }
  }
  await activate('.yearsAction')
  const example=await check(2023)
  const limit=example.bar?.top||height
  for(const r of [first,example]){
   assert([r.proof,r.header,r.controls,r.button].every(x=>x.bottom<limit+1),'above fold')
   if(width===390)assert(r.matrix.bottom<limit)
  }
  const info=await p.locator('.jointLink:visible').first().innerText()
  assert(info.includes('62.523%')&&info.includes('62.756%'))
  assert.match(await get('.originalYear').innerText(),/2022–2023.*−0.310.*\+0.889.*2024–2025.*\+0.025.*\+0.751/s)
  if(task==='small'){await p.screenshot({path:f+'.png'});return}
  if(process.env.MP_FOCUS&&task==='keyboard'){
    assert(example.focus[1]==='yearsAction'&&example.visible,'exception focus')
    await key('Tab')
    const entry=await step('Tab into matrix')
    assert(entry.focus[2].startsWith('2023')&&entry.visible)
    await key('Home');await ready(2016);await key('End');await ready(2025)
    assert((await step('End')).visible)
    await get('.yearsAction').press('Enter');await ready(2023)
    await key('Enter');await ready(2025)
    assert((await step('restore')).focus[1]==='yearsAction','restore focus')
  }else if(!touch){
    await key('Tab');await step('matrix entry')
    await get('.matrix [aria-pressed=true]').press('Home')
    for(let y=2016;y<=2025;y++){
      if(y!==2016)await key('ArrowRight')
      const state=await check(y)
      assert(state.focus[2]?.startsWith(String(y))&&state.visible,'focus '+y)
    }
    await key('ArrowLeft');await check(2024);await key('End');await check(2025)
    await key('Tab');await step('magnitude entry');await key('Home');await check(2016)
    await key('Space');await check(2016)
    await key('End');await check(2025)
    await get('.matrix button[aria-label^="2023 "]').press('Enter');await ready(2023)
  }else{
    await get('.matrix button[aria-label^="2020 "]').tap()
    await step('slow 2020')
    await check(2020)
    assert.match(await get('.storyFinding h1').innerText(),/均上升.*青年/)
    await p.reload();await ready(2020)
    await activate('.topicTabs a[href*=growth]');await get('.topicStudy').waitFor()
    await activate('.topicTabs a[href*=jobs]');await check(2020)
    await activate('.magnitude button[aria-label^="2023 "]');await ready(2023)
  }
  if(process.env.MP_FOCUS){
    await activate('.storyTrend')
    await get('.lead .plot svg').waitFor()
    await p.goBack();await get('.storyTrend:focus').waitFor()
    const tr=await step('trend return')
    assert(tr.visible)
    await activate('.storyAction');await p.waitForURL(/laborYear=/);await p.goBack()
    await get('.storyAction:focus').waitFor()
    assert((await step('lab return')).visible)
    return
  }
  await activate('.storyProof');await activate('#story-evidence summary')
  const proof=await get('#story-evidence').innerText()
  for(const token of ['4.98%','4.67%','14.673%','15.562%','0.889','0.310','1.199','SL.UEM.TOTL.ZS','SL.UEM.1524.ZS','2026-12-22','c30d501ea409'])assert(proof.includes(token),token)
  fs.writeFileSync(f+'-proof.txt',proof);await step('proof');await p.screenshot({path:f+'-proof.png'})
  await activate('a[href="#jobs-why"]');await step('why')
  assert.match(await get('#jobs-why').innerText(),/15–24/)
  await activate('.studySave');await get('.jCompose').waitFor()
  await step('compose');await key('Escape');await get('.jCompose').waitFor({state:'hidden'});await step('cancel')
  const ticks=await p.locator('.laborFigureTick').allTextContents()
  assert.deepEqual(ticks.slice(0,3),ticks.slice(3))
  await activate('.laborScale');assert.equal(await get('.laborScale').getAttribute('aria-pressed'),'false')
  await activate('.laborScale')
  await get('.laborFigureRange').press('ArrowLeft')
  await ready(2022)
  assert.equal(await get('.laborFigureRange').inputValue(),'2022')
  await step('slider')
  await activate('.storyTrend')
  await get('.lead .plot svg').waitFor()
  assert.equal(new URL(p.url()).searchParams.get('job_year'),'2022')
  await p.goBack();await ready(2022);await step('trend return')
  assert.deepEqual(errors,[])
 }finally{
  fs.writeFileSync(f+'.json',JSON.stringify({browser:b.version(),port,task,width,height,events,errors},null,1))
  await context.close()
 }
}
;(async()=>{const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
 try{for(const name of cases)try{await run(b,name);console.log('PASS',name)}catch(e){console.log('FAIL',name,e.message.slice(0,250),e.stack.split('\n').filter(s=>s.includes('check_clarity_access')).slice(0,2));process.exitCode=1}}
 finally{await b.close()}})()
