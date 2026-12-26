// A tall hit area alone isn't enough: try a tap near the edge of each control.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const {origin}=require('./continuity.cjs')
const output=process.argv[3]

async function check(browser,width,height,lang,theme){
  const context=await browser.newContext({
    viewport:{width,height},locale:'zh-CN',isMobile:true,hasTouch:true,reducedMotion:'reduce',serviceWorkers:'block',
  })
  try{
    await context.addInitScript(([locale,mode])=>{
      localStorage.setItem('macropulse.locale.v1',locale)
      localStorage.setItem('macropulse.theme.v1',mode)
    },[lang,theme])
    const errors=[]
    await context.route('**/*',r=>{
      if(r.request().method()==='GET'&&r.request().url().startsWith(origin+'/'))return r.continue()
      errors.push(r.request().url())
      return r.abort()
    })
    const p=await context.newPage()
    p.on('pageerror',e=>errors.push(e.message))
    p.setDefaultTimeout(6000)
    const at=s=>p.locator(s)
    const id=width+'-'+lang+'-'+theme
    const shot=name=>output&&p.screenshot({path:output+'/'+id+'-'+name+'.png'})
    async function measure(selector){
      await p.evaluate(()=>document.fonts.ready)
      const sizes=await at(selector).evaluateAll(nodes=>nodes.map(n=>{
        const {width,height,bottom}=n.getBoundingClientRect()
        return {width,height,bottom}
      }))
      assert.ok(sizes.length)
      for(const size of sizes)assert.ok(size.width>=44&&size.height>=44,id+' '+selector+' '+JSON.stringify(size))
      assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth),width)
      return sizes
    }
    async function tapEdge(el,firstScreen=false){
      if(!firstScreen)await el.evaluate(node=>node.scrollIntoView({block:'center'}))
      const {x,y}=await el.evaluate(n=>{
        const r=n.getBoundingClientRect(),x=r.x+7,y=r.y+6
        if(!n.contains(document.elementFromPoint(x,y)))throw Error('Covered touch target '+n.textContent)
        return {x,y}
      })
      await p.touchscreen.tap(x,y)
    }
    await p.goto(origin+'/?story=jobs&country=CHN&year=2023')
    await at('.storyEvidence').waitFor()
    assert.equal(await at('html').getAttribute('lang'),lang==='zh'?'zh-CN':'en')
    assert.equal((await at('html').getAttribute('data-theme'))??'light',theme)
    const arrows=at('.yearButtons button')
    const years=await measure('.yearButtons button')
    assert.equal(years.length,2)
    assert.equal(await p.evaluate(()=>scrollY),0)
    const bar=await at('.phoneBar').boundingBox()
    assert.ok(years.every(r=>r.bottom<=bar.y),id+' year controls start behind the phone bar')
    await shot('home')
    const slider=at('.laborFigureRange')
    assert.equal(await slider.count(),1)
    assert.equal(await arrows.first().getAttribute('aria-label'),lang==='zh'?'上一年':'Previous year')
    assert.equal(await arrows.last().getAttribute('aria-label'),lang==='zh'?'下一年':'Next year')
    await tapEdge(arrows.first(),true)
    await at('.storyEvidence').waitFor()
    assert.equal(await slider.inputValue(),'2022')
    await tapEdge(arrows.last(),true)
    await at('.storyEvidence').waitFor()
    assert.equal(await slider.inputValue(),'2023')
    await at('.storyCountry select').focus()
    await p.keyboard.press('Tab')
    assert.ok(await arrows.first().evaluate(el=>el===document.activeElement))
    await p.keyboard.press('Enter')
    await at('.storyEvidence').waitFor()
    assert.equal(await slider.inputValue(),'2022')
    await p.keyboard.press('Tab')
    assert.ok(await arrows.last().evaluate(el=>el===document.activeElement))
    await slider.press('ArrowRight')
    await at('.storyEvidence').waitFor()
    assert.equal(new URL(p.url()).searchParams.get('year'),'2023')
    await at('.storyCountry select').selectOption('GBR')
    await at('.storyEvidence').waitFor()
    await measure('.yearButtons button')
    const room=await at('.storyCountry select').evaluate(node=>{
      const text=document.createElement('canvas').getContext('2d')
      const style=getComputedStyle(node)
      text.font=style.font
      return node.clientWidth-parseFloat(style.paddingLeft)-text.measureText(node.selectedOptions[0].text).width
    })
    assert.ok(room>=16,id+' country name collides with dropdown arrow')
    if(output){
      await p.evaluate(()=>window.scrollTo(0,0))
      await shot('long-name')
    }

    // Use the view's actual coverage. Every preset must change the chart.
    const [result]=await Promise.all([
      p.waitForResponse(r=>new URL(r.url()).pathname==='/api/comparison'),
      p.goto(origin+'/?page=comparison&country=JPN&peer=DEU&metric=cpi_inflation&range=5Y'),
    ])
    await at('.cmp-chart').waitFor()
    const groups=(await result.json()).presets.filter(group=>group.key!=='default').map(group=>group.countries).concat([[]])
    const picker=at('.cmp-choice [aria-controls="cmp-countries"]')
    assert.equal(await picker.getAttribute('aria-expanded'),'false')
    assert.ok(await at('#cmp-countries').isHidden())
    const first=await p.evaluate(()=>{
      const controls=[...document.querySelectorAll('button,select,input,summary,a')].filter(e=>{
        const r=e.getBoundingClientRect()
        return r.width>0&&r.height>0&&r.top<innerHeight&&r.bottom>0
      }).length
      const box=s=>document.querySelector(s).getBoundingClientRect()
      return {controls,chart:box('.cmp-chart').y,legend:box('.cmp-legend').bottom,
        gap:box('.cmp-gap').bottom,bar:box('.phoneBar').top}
    })
    assert.ok(first.controls<=30,id+' excessive first-screen controls '+JSON.stringify(first))
    assert.ok(first.gap<=first.bar&&first.legend<=first.chart)
    if(width===390){
      assert.ok(first.legend<=first.bar,id+' legend should be fully visible '+JSON.stringify(first))
      if(lang==='zh')assert.ok(first.chart+200<=first.bar,id+' show the trend on entry')
    }
    await measure('.cmp-formula summary,.cmp-choice [aria-controls="cmp-countries"]')
    await shot('entry')
    await tapEdge(picker,true)
    await at('#cmp-countries').waitFor()
    assert.equal(await picker.getAttribute('aria-expanded'),'true')
    const presets=await measure('.cmp-presets button')
    assert.equal(presets.length,3)
    assert.equal(presets.length,groups.length)
    const strip=await measure('.metricQuick button,.metricAll')
    assert.ok(strip.every(item=>Math.abs(item.bottom-strip[0].bottom)<1),id+' comparison shortcuts should fit one row')
    const jump=await at('.cmp-choice .cmp-jump').boundingBox()
    const toggle=await at('.cmp-choice [aria-controls="cmp-countries"]').boundingBox()
    assert.ok(Math.abs(toggle.y-jump.y)<1,id+' keep the two picker actions together')
    assert.ok((await at('.cmp-chart').boundingBox()).y>first.chart,'Editing should reveal the picker above the plot')
    await shot('presets')
    for(const [i,countries] of groups.entries()){
      await tapEdge(at('.cmp-presets button').nth(i))
      await at(countries.length?'.cmp-chart':'.cmp > [role=status]').waitFor()
      const legend=await at('.cmp-legend span').allTextContents()
      assert.deepEqual(legend.map(s=>s.slice(0,3)),countries)
    }

    if(width===390&&lang==='zh'){
      const survey=new URLSearchParams({page:'comparison',country:'CHN',range:'10Y',metric:'account_ownership_pct',
        opt_group:JSON.stringify(['CHN','JPN','USA','BRA'])})
      await p.goto(origin+'/?'+survey)
      await at('.cmp-chart').waitFor()
      const entries=await measure('.cmp-legend button')
      assert.equal(entries.length,4)
      assert.ok(entries.every(b=>b.bottom<=bar.y),id+' show all four survey readings above the navigation')
      await shot('survey')
    }
    const watched=['USA','CHN','JPN','DEU','GBR']
    const linkHeights=[]
    for(const country of watched){
      await at('.phoneBar [data-to=desk]').tap()
      await at('.deskNav').getByRole('button',{name:lang==='zh'?'指标':'Indicators'}).tap()
      const target=at('.deskCountries a[href="?country='+country+'"]')
      await target.waitFor()
      const links=await measure('.deskCountries .deskLink')
      assert.equal(links.length,watched.length)
      await measure('.deskCountries .deskButton')
      linkHeights.push(...links.map(r=>r.height))
      if(country==='JPN'){
        await target.evaluate(el=>el.scrollIntoView({block:'center'}))
        await shot('watchlist')
      }
      await tapEdge(target)
      await at('.deskNav').waitFor({state:'detached'})
      await at('.lead .plot').waitFor()
      assert.equal(new URL(p.url()).searchParams.get('country'),country)
    }
    assert.deepEqual(errors,[])
    console.log(id,'year bottom',years[0].bottom,'bar',bar.y,'presets',presets.length,'min height',Math.min(...presets.map(r=>r.height)),'links',watched.length,'min height',Math.min(...linkHeights))
  }finally{await context.close()}
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{
    for(const [width,height] of [[320,640],[390,844]]){
      for(const lang of ['en','zh'])for(const theme of ['dark','light'])await check(browser,width,height,lang,theme)
    }
  }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
