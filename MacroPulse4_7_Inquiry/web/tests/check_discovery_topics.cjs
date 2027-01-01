// Continue only the unverified return and changed route from check_topic_modes45.
// Each scenario opens a disposable profile and guards all requests.
const {chromium}=require('playwright-core')
const fs=require('node:fs'),assert=require('node:assert/strict')
const [port,folder,...tasks]=process.argv.slice(2)
assert(tasks.length&&tasks.every(k=>['growth','home','rates'].includes(k))&&/^\d+$/.test(port))
const origin='http://127.0.0.1:'+port
fs.mkdirSync(folder,{recursive:true})
async function scenario(b,task){
  const mobile=task!=='growth',home=task==='home',rates=task==='rates'
  const viewport=mobile?{width:rates?390:320,height:rates?844:680}:{width:1440,height:900}
  const c=await b.newContext({serviceWorkers:'block',hasTouch:mobile,isMobile:mobile,viewport,
    locale:rates?'zh-CN':'en-US',reducedMotion:'reduce',colorScheme:home?'dark':'light'})
  const p=await c.newPage()
  if(!rates)await p.addInitScript(()=>localStorage.setItem('macropulse.locale.v1','en'))
  const report={task,port,viewport,chrome:b.version(),errors:[],calls:[],steps:[]}
  const at=s=>p.locator(s),act=async el=>mobile?el.tap():el.press('Enter')
  p.setDefaultTimeout(7000)
  p.on('pageerror',e=>report.errors.push(e.message))
  await c.route('**/*',route=>{
    const req=route.request(),url=new URL(req.url())
    if(req.method()!=='GET'||url.origin!==origin){report.errors.push(url.pathname);return route.abort()}
    if(url.pathname.startsWith('/api/'))report.calls.push(url.pathname)
    return route.continue()
  })
  const file=name=>folder+'/'+task+'-'+name
  const shot=async name=>{
    await p.evaluate(()=>document.fonts.ready)
    const phase=await p.evaluate(()=>({title:document.querySelector('.topicStudy h1')?.innerText,
      year:document.querySelector('.topicFinding b')?.textContent,active:document.activeElement.id,top:scrollY,
      open:document.querySelector('.topicStudy details')?.open,href:location.search,
      mode:document.querySelector('.topicMode [aria-pressed=true]')?.innerText,
      overflow:document.documentElement.scrollWidth>innerWidth+1}))
    report.steps.push({name,...phase})
    await p.screenshot({path:file(name+'.png')})
    assert(!phase.overflow)
    return phase
  }
  try{
    await p.goto(origin+'/?story='+(home?'prices&country=DEU&year=2020&topicEnd=2022&home=1':
      rates?'rates&country=CHN&year=2023&topicEnd=2024&topicMode=1':'growth&country=DEU&year=2020&topicEnd=2025&topicMode=1'))
    const mode=at('.topicMode button')
    const link=at('#topic-pair')
    await mode.first().waitFor()
    if(home){
      const shared=async (tag,iso,y)=>{
        const state=await shot(tag),params=new URLSearchParams(state.href)
        assert.equal(state.year,y)
        assert.equal(params.get('story'),'prices')
        assert.equal(params.get('country'),iso)
        assert.equal(params.get('home'),'1')
        assert.equal(params.get('topicEnd'),'2022')
        assert.equal(await at('.markets .quote').count(),4)
        assert((await at('.topicBand').last().innerText()).includes('2012'))
      }
      await act(at('.topicDates button').first())
      await shared('start','DEU','2013')
      await act(mode.last())
      await at('.topicControls .storyCountry select').selectOption('GBR')
      await shared('changed','GBR','2013')
      await p.reload()
      await mode.first().waitFor()
      await shared('reload','GBR','2013')
      await at('.topicControls .storyCountry select').selectOption('DEU')
      await at('.topicControls>select').selectOption({label:'2020'})
      await shared('back','DEU','2020')
      await act(at('.topicControls>button').first())
      assert.equal(await at('.topicAudit tr[aria-current=true] th').innerText(),'2020')
    }else{
      await act(at('.topicControls>button').first())
      await at('.topicStudy>details[open] summary:focus').waitFor()
      if(!rates){
        const dl=p.waitForEvent('download')
        await act(at('.topicStudy .labActions button'))
        await (await dl).saveAs(file('before.csv'))
      }
      await link.scrollIntoViewIfNeeded()
      await link.focus()
      const start=await shot('before')
      await act(link)
      await at('.pairPlan').waitFor()
      await p.goBack()
      await at('#topic-pair:focus').waitFor()
      const after=await shot('back')
      for(const field of ['title','year','mode','open','href','active'])assert.equal(after[field],start[field])
      assert(Math.abs(after.top-start.top)<=4)
      assert.equal(after.open,true)
      if(!rates){
        await act(mode.first())
        await p.evaluate(()=>scrollTo(0,0))
        const restored=await shot('restore')
        assert.match(restored.mode,/-0.838/)
        assert.equal(restored.year,'2020')
        const dl=p.waitForEvent('download')
        await act(at('.topicStudy .labActions button'))
        await (await dl).saveAs(file('change.csv'))
        const sample=await at('.topicCases button[aria-pressed=false]').first().innerText()
        await act(at('.topicCases button[aria-pressed=false]').first())
        assert.equal((await shot('exception')).year,sample)
        await act(mode.last())
        await act(at('.topicLatest'))
        assert(!(new URL(p.url()).searchParams.has('topicEnd')))
        assert(new URL(p.url()).searchParams.has('topicMode'))
        await p.goto(origin+'/?story=growth&country=DEU&year=1909&topicEnd=1909')
        await link.waitFor()
        assert.match(await at('.topicCases').innerText(),/Comparable 0/)
        assert.equal(await at('.topicScatter svg,.topicSensitivity').count(),0)
        assert.equal(await at('.topicFit b').innerText(),'r = —')
        await shot('no-pairs')
      }
    }
    assert.deepEqual(report.errors,[])
    report.passed=true
    console.log('PASS',task)
  }catch(e){report.failure=e.stack;console.error(e);process.exitCode=1;await p.screenshot({path:file('failure.png')})}
  finally{fs.writeFileSync(file('result.json'),JSON.stringify(report,null,2));await c.close()}
}
;(async()=>{
  const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{for(const t of tasks)await scenario(b,t)}finally{await b.close()}
})()
