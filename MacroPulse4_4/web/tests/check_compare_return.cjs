// B05 · the same entry, keyboard focus and scroll survive a range change.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const {origin}=require('./continuity.cjs')
async function check(browser,width){
  const touch=width===390
  const ctx=await browser.newContext({viewport:{width,height:touch?844:900},hasTouch:touch,isMobile:touch,serviceWorkers:'block',locale:'zh-CN',reducedMotion:'reduce'})
  const errors=[]
  try{
    await ctx.route('**/*',r=>r.request().url().startsWith(origin+'/')&&r.request().method()==='GET'?r.continue():r.abort())
    const p=await ctx.newPage()
    p.setDefaultTimeout(18000)
    p.on('pageerror',e=>errors.push(e.message))
    const fire=async el=>touch?el.tap():el.press('Enter')
    for(const [source,selector] of [['overview','.exploreLinks [data-view=comparison]'],['overview','.compareLink'],
      ...(!touch?[['country','aside [data-shortcut=comparison]']]:[]),['country','.countryLead .openComparison'],
      ['story','.storyTypes a[href*="comparison"]'],['research','.economyOffer a']]){
      if(process.env.MP4_REMAINING==='1'&&width===390&&source==='overview')continue
      const link=source==='story'?'?story=jobs&country=CHN&year=2023':'?page='+source+'&country=JPN&metric=cpi_inflation&range=10Y'
      await p.goto(origin+'/'+link)
      if(source==='story')await p.locator('.laborFigureValue').first().waitFor()
      if(source==='research'){
        const input=p.locator('.studyHome input')
        await input.fill('中国和日本过去十年的通胀率哪个更高？')
        await input.press('Enter')
      }
      const entry=p.locator(selector).first()
      await entry.waitFor().catch(async error=>{console.error(p.url(),errors,(await p.locator('body').innerText()).slice(-340));throw error})
      await entry.evaluate(e=>e.scrollIntoView({block:'center'}))
      if(!touch)await entry.focus()
      await p.waitForTimeout(150)
      const prev=await p.evaluate(()=>[location.href,scrollY])
      await fire(entry)
      await p.locator('.cmp-chart').waitFor()
      await fire(p.getByRole('button',{name:'5年',exact:true}))
      const back=p.locator('.returnFromComparison')
      await back.waitFor()
      await fire(back)
      await entry.waitFor().catch(async error=>{console.error(p.url(),errors,(await p.locator('body').innerText()).slice(-340));throw error})
      await p.waitForTimeout(480)
      const next=await entry.evaluate(e=>[location.href,scrollY,e===document.activeElement])
      const restored=new URL(next[0])
      if(source==='country'&&restored.searchParams.has('opt_peer')){
        assert.equal(JSON.parse(restored.searchParams.get('opt_peer')),await p.locator('.countryLead select').inputValue())
        restored.searchParams.delete('opt_peer')
      }
      assert.equal(restored.href,prev[0],selector)
      if(!next[2])console.error(await p.evaluate(()=>[history.state,document.activeElement?.className,scrollY]))
      assert.ok(next[2],selector+' must receive focus')
      const delta=Math.abs(next[1]-prev[1])
      console.log(width,selector,'scroll difference',delta)
      assert.ok(delta<24,selector)
    }
    assert.deepEqual(errors,[])
  }finally{await ctx.close()}
}
;(async()=>{
  const b=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{for(const w of [390,1440])await check(b,w)}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
