// Entry from the last selected metric, independent country coverage and local evidence.
const {chromium}=require('playwright-core')
const {readFile}=require('node:fs/promises')
const assert=require('node:assert/strict')
const {origin}=require('./continuity.cjs')
const out=process.env.MP4_OUTPUT
async function check(browser,kind) {
  const mobile=kind==='phone'||kind==='digest-phone'
  const p=await browser.newPage({viewport:{width:mobile?390:kind==='digest'?1470:1440,height:mobile?844:900},
    hasTouch:mobile,isMobile:mobile,colorScheme:kind.startsWith('digest')?(mobile?'light':'dark'):mobile?'dark':'light',locale:'zh-CN',serviceWorkers:'block',reducedMotion:'reduce'})
  p.setDefaultTimeout(6500)
  const at=s=>p.locator(s)
  const errors=[],requests=[]
  let offline=kind==='retry'
  let posted=0,expected=0
  await p.route('**/*',async r=>{
    const req=r.request(),u=new URL(req.url())
    if(kind==='model'&&u.origin===origin){
      // Model responses exist only in this isolated browser fixture.
      if(u.pathname==='/api/brief-topics/analysis'){
        posted++
        assert.equal(posted,expected)
        assert.equal(req.method(),'POST')
        assert.equal(req.postData(),null)
        const h=req.headers()
        assert.equal(h['x-macropulse-intent'],'interpret-once')
        assert.equal(h['x-macropulse-report'].length,64)
        const {country,topic,lang}=Object.fromEntries(u.searchParams)
        return r.fulfill({json:{country,topic,lang,batch:h['x-macropulse-batch'],
          input_id:posted===1?h['x-macropulse-report']:'stale',
          ai:{state:'completed',refs:[0,1],reading:{
            title:'模拟研判已返回',finding:'模拟分析的主题依据',limit:'模拟的相反解释',watch:'模拟复查条件'
          }}}})
      }
      if(req.method()==='GET'&&['/api/overview','/api/brief-topics'].includes(u.pathname)){
        const response=await r.fetch()
        const data=await response.json()
        if(u.pathname==='/api/overview'){
          data.frozen=false
          data.retrieved=new Date().toISOString()
        }else{
          data.can_interpret=true
          for(const set of data.topics)for(const n of Object.values(set))delete n.reading
        }
        return r.fulfill({response,json:data})
      }
    }
    if(u.origin!==origin||req.method()!=='GET'){errors.push(req.method()+' '+u.pathname);return r.abort()}
    if(u.pathname==='/api/brief-topics'){
      requests.push(u.search)
      if(offline)return r.fulfill({status:503,json:{error:'Offline test'}})
    }
    return r.continue()
  })
  p.on('pageerror',e=>errors.push(e.message))
  async function shot(name){
    await p.evaluate(()=>document.fonts.ready)
    const cut=await p.evaluate(()=>[document.documentElement,...document.querySelectorAll('.brMenu a,.brRelated a,.brTopic,.brChart,.brFeatures,.brSeries,.brTopic table,.brCollection')].filter(el=>el.scrollWidth>el.clientWidth+2).map(el=>el.className||el.tagName))
    assert.deepEqual(cut,[])
    if(out)await p.screenshot({path:out+'/'+name+'.png'})
  }
  async function read(id){
    const a=at('.brMenu a[href$="opt_brief='+id+'"]')
    if(mobile)await a.tap()
    else await a.click()
    await at('.brMenu a[aria-current][href$="opt_brief='+id+'"]').waitFor()
  }
  try{
    if(kind==='model'){
      await p.goto(origin+'/?country=USA&metric=unemployment_rate&range=10Y&page=briefing&opt_brief=growth')
      const ask=at('.brTopic .brAiGenerate')
      await ask.waitFor()
      assert.equal(posted,0)
      expected++
      await ask.click()
      await at('.brTopic h2').filter({hasText:'模拟研判已返回'}).waitFor()
      assert.match(await at('.brTopic .brTag').innerText(),/待核对/)
      await read('jobs')
      assert.equal(posted,1)
      const before=await at('.brTopic h2').innerText()
      expected++
      await ask.click()
      await at('.brTopic [role=status]').filter({hasText:'未重试'}).waitFor()
      assert.equal(await at('.brTopic h2').innerText(),before)
      assert.equal(posted,2)
    }else if(kind==='argument'){
      await p.goto(origin+'/?country=USA&metric=unemployment_rate&range=10Y&page=briefing&opt_brief=growth')
      await at('.brGrowth').waitFor()
      assert.match(await at('.brTopic h2').innerText(),/人均产出/)
      assert.match(await at('.brAngles').innerText(),/约七成/)
      assert.doesNotMatch(await at('.brTopic').innerText(),/108.096/)
      assert.equal(await at('.brTopic .brAiGenerate').count(),0)
      assert.deepEqual(await at('.brGrowth tbody tr td:last-child').allTextContents(),['-0.63','-0.44','-0.18'])
      await shot('us-growth')
      await at('.brMeasures button').nth(3).click()
      assert.match(await at('.brSeries figcaption').innerText(),/总体失业率/)
      await at('.brMath summary').click()
      assert.match(await at('.brMath').innerText(),/108.096/)
      const [file]=await Promise.all([p.waitForEvent('download'),at('.brTopic .brLinks button').first().click()])
      const d=JSON.parse(await readFile(await file.path(),'utf8'))
      assert.equal(d.reading.title,await at('.brTopic h2').innerText())
      assert.equal(d.series.length,5)
      assert.equal(d.series[2].subject,'perCapita')
      assert.equal(d.input_id.length,64)
      assert.equal(d.comparison.rows.length,3)
      for(const id of ['fiscal','rates','structure','jobs','trade','population']){
        await read(id)
        assert.match(await at('.brTopic .brTag').innerText(),/AI 解读/)
        assert.ok((await at('.brAngles p').first().innerText()).length>35)
        if(id==='trade')await shot('us-trade')
      }
      await read('growth')
      await p.setViewportSize({width:390,height:844})
      await p.emulateMedia({colorScheme:'dark'})
      await shot('us-growth-390')
      await p.setViewportSize({width:320,height:740})
      await at('header .languageSwitch button').last().click()
      assert.match(await at('.brTopic h2').innerText(),/output per person/)
      await at('.brGrowth').scrollIntoViewIfNeeded()
      await shot('us-growth-320')
      await at('.briefEconomy').selectOption('DEU')
      await at('.brGrowth').waitFor()
      assert.match(await at('.brChart').innerText(),/0.50 pp/)
      assert.deepEqual(requests,['?country=USA','?country=DEU'])
    }else if(kind.startsWith('digest')){
      const iso=mobile?'CHN':'USA'
      const entry=mobile?'?page=briefing&country=CHN':'?country=USA&metric=unemployment_rate&range=10Y&page=briefing&opt_brief=summary'
      await p.goto(origin+'/'+entry)
      await at('.brRelated').waitFor()
      const headlines=at('.brRelated a')
      assert.equal(await headlines.count(),3)
      assert.equal(await at('.brMenu a[aria-current]').innerText(),'国别专题')
      assert.equal(await at('.brSubjects a').count(),8)
      assert.equal(await at('.brMenu .brFeatures a').count(),3)
      assert.equal(await at('.brDigest,.brRelated p,.brMenu a[href*="opt_brief=summary"]').count(),0)
      assert.equal(await at('.brMenu .brFeatures small').count(),mobile?0:2)
      assert.match(await headlines.nth(1).innerText(),iso==='USA'?/2024/:/2025/)
      assert.equal(await at('.brArticle .brIssue').count(),1)
      assert.match(await at('.brIssue h2').innerText(),mobile?/工业利润/:/数百万个空缺/)
      const position=await p.evaluate(()=>['.brMenu','.brIssue','.brRelated'].map(s=>document.querySelector(s).getBoundingClientRect().toJSON()))
      assert.ok(position[1].top>=position[0].bottom&&position[1].top-position[0].bottom<32)
      assert.ok(position[2].top>position[1].bottom)
      await shot('feature-'+iso)
      const depth=await p.evaluate(()=>history.length)
      await read('feature')
      assert.equal(await p.evaluate(()=>history.length),depth)
      const target=headlines.nth(mobile?0:1)
      const question=await target.locator('strong').innerText()
      if(mobile)await target.tap()
      else await target.click()
      await at('.brSeries svg').waitFor()
      assert.equal(await at('.brTopic h2').innerText(),question)
      assert.equal(await at('.brSeries svg text').count(),4)
      await shot('detail-'+iso)
      if(!mobile){
        await at('.brSeries svg').press('Home')
        assert.equal(await at('.brSeries svg').getAttribute('aria-valuenow'),'0')
        await at('.brSeries .plotWindow button').first().click()
        assert.ok(await at('.brSeries .plotWindow [role=status]').isVisible())
      }
      await p.goBack()
      await at('.brRelated').waitFor()
      assert.equal(new URL(p.url()).search,entry)
      assert.equal(await at('.brArticle .brIssue').count(),1)
      assert.deepEqual(requests,['?country='+iso])
      if(mobile){
        await p.setViewportSize({width:320,height:740})
        await at('header .languageSwitch button').last().tap()
        await at('.briefEconomy').selectOption('USA')
        await at('.brIssue h2').filter({hasText:/Millions of openings/}).waitFor()
        assert.deepEqual(await at('.brMenu .brFeatures small').allTextContents(),['No USA coverage','No USA coverage'])
        await read('industry')
        assert.match(await at('.brCollection').innerText(),/No cited feature/)
        await shot('industry-320-en')
        await at('.brCollection a[href*="country=DEU"]').tap()
        await at('.brCollection .brCitations a').first().waitFor()
        assert.equal(await at('.brMenu .brFeatures a[aria-current] small').count(),0)
        await at('.brCollection a[href$="opt_brief=feature"]').tap()
        await at('.brIssue h2').waitFor()
        assert.equal(await at('.brMenu a[aria-current]').innerText(),'Country feature')
        assert.equal(await at('.briefEconomy').inputValue(),'DEU')
        assert.deepEqual(requests,['?country=CHN','?country=USA','?country=DEU'])
      }
    }else if(kind==='desktop'){
      await p.goto(origin+'/?country=CHN&metric=unemployment_rate&range=10Y')
      await at('aside [data-shortcut=briefing]').click()
      await at('.brIssue h2').waitFor()
      assert.equal(await at('.brSubjects a').count(),8)
      assert.match(await at('.brIssue h2').innerText(),/工业利润/)
      await shot('country')
      for(const topic of ['growth','rates','fiscal','population','structure','jobs','trade']){
        await read(topic)
        await at('.brTopic h2').waitFor()
        console.log(topic,await at('.brTopic h2').innerText())
        if(topic==='trade'){
          assert.equal(await at('.brSeries svg').count(),1)
          assert.match(await at('.brTopic').innerText(),/IMF[\s\S]*9\.12%[\s\S]*1\.48%/)
          assert.match(await at('.brSeries small').innerText(),/TX_RPCH/)
          await shot('china-trade')
          assert.match(await at('.brTopic .brPace').innerText(),/进口放缓更多.*6\.70.*7\.64/)
          await at('.brTopic [data-br-link=contribution]').click()
          const chapter=at('#brief-net-exports-2025:focus')
          await chapter.waitFor()
          assert.match(await chapter.innerText(),/净出口拉动 1\.6 个百分点/)
          await chapter.locator('a[href^="https://www.stats.gov.cn/"]').first().waitFor()
          await p.goBack()
          await at('.brTopic [data-br-link=contribution]:focus').waitFor()
        }else{
          const plot=at('.brSeries svg'),prev=await plot.getAttribute('aria-valuetext')
          await plot.press('ArrowLeft')
          assert.notEqual(await plot.getAttribute('aria-valuetext'),prev)
          if(topic==='rates')await shot('rates')
        }
      }
      assert.deepEqual(requests,['?country=CHN'])
      await at('.briefEconomy').selectOption('BRA')
      await at('.brSeries').waitFor()
      assert.match(p.url(),/opt_brief=trade/)
      await at('.brMeasures button').last().click()
      assert.match(await at('.brSeries figcaption').innerText(),/进口/)
      const [file]=await Promise.all([p.waitForEvent('download'),at('.brTopic .brLinks button').first().click()])
      const report=JSON.parse(await readFile(await file.path(),'utf8'))
      assert.deepEqual([report.country,report.topic],['BRA','trade'])
      assert.ok(report.batch.length===64&&report.series.length===2)
      assert.equal(await at('.brTopic [data-br-link=contribution]').count(),0)
      const evidence=at('.brTopic details:not(.brMath)')
      await evidence.first().locator('summary').click()
      const source=evidence.last()
      await source.locator('summary').click()
      const raw=report.series.at(-1).points.at(-1)[1]
      assert.equal(parseFloat(await source.locator('tr td').last().innerText()),raw)
      await source.locator('a').first().click()
      await at('.referenceRow').first().waitFor()
      assert.match(p.url(),/subject=imports/)
      await p.goBack()
      await at('.brSeries').waitFor()
      assert.equal(await at('.briefEconomy').inputValue(),'BRA')
      await source.locator('a:focus').waitFor()
      assert.equal(await at('.brTopic details:not(.brMath)[open]').count(),2)
      assert.match(await at('.brSeries figcaption').innerText(),/进口/)
      await read('industry')
      await at('.brCollection .brCitations a').first().waitFor()
      assert.match(await at('.brCollection').innerText(),/工业/)
      assert.deepEqual(requests,['?country=CHN','?country=BRA'])
    }else if(mobile){
      await p.goto(origin+'/?page=briefing&country=USA&opt_brief=prices')
      await at('.brSeries').waitFor()
      assert.match(await at('.brTopic').innerText(),/2024/)
      assert.doesNotMatch(await at('.brTopic').innerText(),/失业率/)
      await shot('prices-390')
      await p.setViewportSize({width:320,height:740})
      await at('header .languageSwitch button').last().tap()
      assert.match(await at('.brSeries').innerText(),/CPI/)
      await shot('prices-320-en')
      await read('consumption')
      assert.match(await at('.brCollection').innerText(),/No cited feature/)
      await at('.brCollection a[href*="country=JPN"]').tap()
      await at('.brCollection .brCitations a').first().waitFor()
      assert.equal(await at('.briefEconomy').inputValue(),'JPN')
      await read('fiscal')
      await at('.brTopic .brDetails').first().locator('summary').tap()
      assert.match(await at('.brTopic').innerText(),/FY 2025/)
      await shot('japan-320-en')
      assert.deepEqual(requests,['?country=USA','?country=JPN'])
    }else if(kind==='retry'){
      await p.goto(origin+'/?page=briefing&country=DEU&opt_brief=rates')
      await p.getByText(/Offline test/).waitFor()
      await at('.brPage .briefReading').waitFor()
      offline=false
      await at('.brPage [role=alert] button').click()
      await at('.brSeries').waitFor()
      assert.match(await at('.brTopic').innerText(),/1998/)
      assert.deepEqual(requests,['?country=DEU','?country=DEU'])
    }else throw Error('Unknown case')
    assert.deepEqual(errors,[])
    console.log('PASS',kind,requests)
  }catch(e){console.error(kind,e.message,p.url(),errors);if(out)await p.screenshot({path:out+'/'+kind+'-error.png'});process.exitCode=1}
  finally{await p.close()}
}
;(async()=>{
  const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{for(const name of process.argv.slice(3))await check(b,name)}
  finally{await b.close()}
})()
