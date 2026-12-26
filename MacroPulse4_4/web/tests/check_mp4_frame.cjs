const {chromium}=require('playwright-core'),assert=require('node:assert/strict')
const origin='http://127.0.0.1:'+Number(process.argv[2])
const out=process.env.MP4_OUTPUT
const pages={
 watch:['?country=CHN&metric=unemployment_rate&range=10Y','.lead .plot svg'],
 home:['','.laborFigureValue'],lookup:['?page=overview&country=JPN&metric=cpi_inflation','.lead svg'],
 cross:['?page=comparison&country=JPN&peer=DEU&metric=cpi_inflation&cmp_from=2023&cmp_through=2023','.cmp-gap'],
 daily:['?daily=1','.daily'],lab:['?page=research&country=CHN','.studyHome'],
 country:['?page=country&country=USA','.countryProfile'],brief:['?page=briefing&country=USA','.brPanel']
}
async function watchFlags(p,tag,lang){
  const mobile=p.viewportSize().width<1101
  if(mobile)await p.locator('header .mobile.icon').tap()
  const nav=p.locator(mobile?'dialog.nav nav':'aside nav')
  const rows=nav.locator('button:has(> img.flag)')
  const names=lang==='en'?['United States','China','Japan','Germany','United Kingdom']:['美国','中国','日本','德国','英国']
  assert.deepEqual(await rows.allTextContents(),names)
  await rows.last().scrollIntoViewIfNeeded()
  const images=await rows.locator('img').evaluateAll(async flags=>Promise.all(flags.map(async img=>{
    await img.decode()
    const box=img.getBoundingClientRect()
    return {src:img.currentSrc,visible:box.width>0&&box.height>0&&img.naturalWidth>0,
      height:img.parentElement.getBoundingClientRect().height}
  })))
  assert.equal(new Set(images.map(i=>i.src)).size,names.length)
  assert.ok(images.every(i=>i.visible&&(!mobile||i.height>=44)))
  const current=nav.locator('button[aria-current=true] img.flag')
  assert.equal(await current.getAttribute('src'),await p.locator('h1 .flag').getAttribute('src'))
  await p.screenshot({path:out+'/'+tag+'-list.png'})
  if(mobile)await rows.nth(2).tap()
  else await rows.nth(2).click()
  await p.waitForURL(url=>url.searchParams.get('country')==='JPN')
  await p.locator('h1 button').filter({hasText:names[2]}).waitFor()
  assert.equal(await p.locator('h1 .flag').getAttribute('src'),images[2].src)
  console.log(tag,'watchlist',names,images.map(i=>i.height),'CHN -> JPN')
}
;(async()=>{
 const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
 try{
  for(const tag of process.argv.slice(3)){
    const [name,x,theme,lang]=tag.split('-'),[link,selector]=pages[name]
    const width=Number(x),p=await b.newPage({viewport:{width,height:width<700?844:900},colorScheme:theme,hasTouch:width<700,isMobile:width<700,locale:'zh-CN',serviceWorkers:'block',reducedMotion:'reduce'})
    const errors=[]
    await p.route('**/*',r=>new URL(r.request().url()).origin===origin?r.continue():r.abort())
    p.on('pageerror',e=>errors.push(e.message))
    try{
      p.setDefaultTimeout(4500)
      await p.goto(origin+'/'+link)
      await p.locator(selector).first().waitFor()
      if(lang==='en')await p.locator('header .languageSwitch button').last().click()
      await p.evaluate(()=>document.fonts.ready)
      await p.waitForTimeout(240)
      if(name==='watch')await watchFlags(p,tag,lang)
      const info=await p.evaluate(()=>{
        const rect=s=>document.querySelector(s)?.getBoundingClientRect()
        return {overflow:document.documentElement.scrollWidth-innerWidth,
          cta:rect('.storyAction')?.bottom,bar:rect('.phoneBar')?.y,
          local:[...document.querySelectorAll('main button,.marketRow,.storyCopy h1,.cmdPlan')].filter(e=>e.clientWidth&&e.scrollWidth>e.clientWidth+3).map(e=>[e.className,e.scrollWidth-e.clientWidth]).slice(0,5)}
      })
      console.log(tag,info)
      assert.deepEqual(errors,[])
      assert.equal(info.overflow,0)
      if(width===390&&lang!=='en'&&info.cta)assert.ok(info.cta<=info.bar)
    }catch(e){console.log('FAIL',tag,e.message,errors);process.exitCode=1}
    finally{await p.screenshot({path:out+'/'+tag+'.png'});await p.close()}
  }
 }finally{await b.close()}
})()
