// E14: confirm the requested years before any comparison request.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const {origin}=require('./continuity.cjs')

async function check(browser,width,height){
  const ctx=await browser.newContext({
    viewport:{width,height},locale:'zh-CN',serviceWorkers:'block',hasTouch:width<=390,isMobile:width<=390,
  })
  try{
    const errors=[],requests=[]
    await ctx.route('**/*',route=>{
      const request=route.request(),url=new URL(request.url())
      if(request.method()!=='GET'||url.origin!==origin){
        errors.push('Unexpected request '+url.pathname)
        return route.abort()
      }
      if(url.pathname.startsWith('/api/'))requests.push(url)
      return route.continue()
    })
    const page=await ctx.newPage()
    page.setDefaultTimeout(9000)
    page.on('pageerror',e=>errors.push(e.message))
    const at=selector=>page.locator(selector)
    const ask=async question=>{
      const input=at('.guideAsk input')
      await input.fill(question)
      await input.press('Enter')
    }
    const checkWidth=async()=>{
      const excess=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)
      assert.ok(excess<=1,'Horizontal overflow at '+width)
    }
    await page.goto(origin+'/?page=research&country=USA')
    const input=at('.studyHome input')
    await input.waitFor()
    const year=Number((await at('.batchSummary time').getAttribute('datetime')).slice(0,4))
    await input.fill('中国和日本过去十年的通胀率哪个更高？')
    await input.press('Enter')
    const offer=at('.economyOffer')
    const link=offer.locator('a')
    await link.waitFor()
    const title=await offer.locator('h2').innerText()
    assert.match(title,/中国.*日本.*(?:CPI|通胀)/)
    assert.equal(await offer.locator('p strong').first().innerText(),(year-10)+'–'+(year-1))
    assert.match(await offer.innerText(),/按指定日历年比较/)
    const covered=await offer.locator('p').filter({hasText:'两国均有记录'}).innerText()
    assert.equal(await offer.locator('.guideAxis').count(),2)
    assert.equal(await at('.guideResult').count(),0)
    await checkWidth()
    const address=await link.getAttribute('href')
    assert.deepEqual(Object.fromEntries(new URLSearchParams(address)),{
      page:'comparison',country:'CHN',peer:'JPN',metric:'cpi_inflation',cmp_from:String(year-10),cmp_through:String(year-1),
    })
    await page.getByRole('button',{name:'English',exact:true}).click()
    await offer.getByText(/Compare the stated calendar years/).waitFor()
    await checkWidth()
    assert.equal(await link.getAttribute('href'),address)
    await page.getByRole('button',{name:'中文',exact:true}).click()
    const charts=()=>requests.filter(url=>url.pathname==='/api/comparison')
    assert.equal(charts().length,0)
    assert.ok(!decodeURIComponent(page.url()).includes('哪个'))
    const [response]=await Promise.all([
      page.waitForResponse(r=>new URL(r.url()).pathname==='/api/comparison'),
      link.click(),
    ])
    const matrix=await response.json()
    const common=matrix.common.map(p=>Number(p.slice(0,4))).filter(y=>y>=year-10 && y<year)
    assert.ok(covered.includes(' · '+common.length+' 年'))
    if(common.length){
      const years=common.length>1 && common.at(-1)-common[0]+1===common.length?
        common[0]+'–'+common.at(-1):common.join('、')
      assert.ok(covered.includes(' · '+years))
    }
    await at('.cmp-chart').waitFor()
    assert.equal(charts().length,1)
    assert.equal(charts()[0].searchParams.get('countries'),'CHN,JPN')
    assert.equal(charts()[0].searchParams.get('metric'),'cpi_inflation')
    assert.deepEqual(matrix.periods.map(p=>Number(p.slice(0,4))),Array.from({length:10},(_,i)=>year-10+i))
    for(const url of [charts()[0],new URL(page.url())]){
      assert.equal(url.searchParams.has('range'),false)
      assert.equal(url.searchParams.get('cmp_from'),String(year-10))
      assert.equal(url.searchParams.get('cmp_through'),String(year-1))
    }
    assert.deepEqual(await at('.cmp section:first-child .cmp-pills [aria-pressed=true]').allTextContents(),['CHN','JPN'])
    if(width===390||width===1440){
      await page.goto(origin+'/?page=research&country=JPN&guide=1')
      await ask('日本与美国 2000–2004 年失业率对比')
      await link.waitFor()
      assert.match(await offer.innerText(),/2000–2004/)
      const dated=new URLSearchParams(await link.getAttribute('href'))
      assert.deepEqual(['cmp_from','cmp_through','range'].map(k=>dated.get(k)),['2000','2004',null])
      for(const question of ['预测美国和日本通胀','中国和日本核心通胀率','日本与中国通胀和失业率']){
        await ask(question)
        await at('.studyGuide [role=status]').waitFor()
        assert.equal(await offer.count(),0)
      }
      const profiles=()=>requests.filter(url=>url.pathname==='/api/country')
      await ask('日本'+(year+4)+'年的失业率是多少？')
      await at('.studyGuide [role=status]').filter({hasText:'历史年份'}).waitFor()
      const confirm=page.getByRole('button',{name:'确认并查看数据'})
      assert.ok(await confirm.isDisabled())
      assert.equal(profiles().length,0)
      await ask('日本近五年物价涨得快吗？')
      await confirm.click()
      await at('.indicatorValues').waitFor()
      assert.equal(profiles().length,1)
      const periods=await at('.indicatorValues tbody tr').evaluateAll(rows=>rows
        .filter(r=>r.cells[1].innerText!=='—').map(r=>r.cells[0].innerText))
      assert.ok(periods.length>0 && periods.length<=5)
      assert.ok((await at('.indicatorValues').innerText()).includes(periods.length+'/5'))
      if(!periods.includes(String(year))){
        assert.ok((await at('.indicatorValues').innerText()).includes('缺 '+year))
      }
      const full=page.getByRole('button',{name:/改看最近五个完整年/})
      if(await full.count()){
        await full.click()
        await at('.indicatorValues').filter({hasText:'5/5'}).waitFor()
        const applied=new URL(page.url()).searchParams
        assert.equal(applied.get('from'),String(year-5))
        assert.equal(applied.get('through'),String(year-1))
      }
      assert.equal(charts().length,1)
      await checkWidth()
      // The five remaining questions in the previous 3.1 review.
      for(const [question,message] of [
        ['西班牙2024年的通胀率是多少？',/已收录的经济体/],
        ['中国2020年后房价涨了多少？',/中国.*住房价格.*2021/],
      ]){
        await ask(question)
        await at('.studyGuide [role=status]').filter({hasText:message}).waitFor()
        assert.equal(await at('.guideResult,.economyOffer').count(),0)
        assert.equal(await page.getByRole('button',{name:/^确认并/}).count(),0)
      }
      for(const [question,label,selector,api,expected] of [
        ['美国2010年至2023年经济增长和失业率有什么关系？','确认并运行研究','#study-save','research',
          {country:'USA',x:'gdp_real_growth',y:'unemployment_rate',ty:'pp_change',start:'2010-01-01',end:'2023-12-31'}],
        ['2023年中国青年失业率和总体失业率相比如何？','确认并核对','.guideResult table','labor',
          {country:'CHN',year:'2023'}],
        ['美国2020年至2023年GDP增速和通胀率有什么关系？','确认并分析关系','.pairedStudy','research',
          {country:'USA',x:'gdp_real_growth',y:'cpi_inflation',ty:'level',start:'2020-01-01',end:'2023-12-31'}],
      ]){
        await page.goto(origin+'/?page=research&country=JPN&guide=1')
        await at('.guideAsk input').waitFor()
        const count=()=>requests.filter(u=>u.pathname==='/api/'+api).length
        const before=count()
        await ask(question)
        const button=page.getByRole('button',{name:label,exact:true})
        await button.waitFor()
        assert.equal(count(),before)
        await button.click()
        await at(selector).waitFor()
        const request=requests.findLast(u=>u.pathname==='/api/'+api)
        assert.equal(count(),before+1)
        for(const [name,value] of Object.entries(expected))assert.equal(request.searchParams.get(name),value)
        assert.equal(new URL(page.url()).searchParams.get('country'),expected.country)
      }
      console.log('3.1 research review',width,'8/8 questions passed')
    }
    assert.deepEqual(errors,[])
    console.log('E14',width,covered,'· explicit comparison, period and coverage checks passed')
  }finally{await ctx.close()}
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{
    for(const args of [[320,640],[390,844],[1024,768],[1440,900]])await check(browser,...args)
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
