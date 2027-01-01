// Synthetic fixtures only. Exercise the visible controls before opening the full editor.
const assert = require('node:assert/strict')
const {chromium} = require('playwright-core')
const origin='http://127.0.0.1:'+Number(process.argv[2])
const out=process.env.MP4_OUTPUT
const cases={desktop:[1470,776,'zh','dark'],phone:[320,640,'en','light'],touch:[390,844,'zh','dark']}

async function check(browser,id){
  const [width,height,lang,colorScheme]=cases[id],mobile=width<600
  const page=await browser.newPage({viewport:{width,height},locale:lang==='zh'?'zh-CN':'en-US',
    isMobile:mobile,hasTouch:mobile,serviceWorkers:'block',reducedMotion:'reduce',colorScheme})
  const errors=[],requests=[]
  page.setDefaultTimeout(13000)
  page.on('pageerror',e=>errors.push(e.message))
  await page.addInitScript(lang=>localStorage.setItem('macropulse.locale.v1',lang),lang)
  await page.route('**/*',route=>{
    const req=route.request(),url=new URL(req.url())
    if(url.origin!==origin||req.method()!=='GET'&&(req.method()!=='POST'||url.pathname!=='/api/personal')){
      errors.push(url.pathname);return route.abort()
    }
    if(req.method()==='POST')requests.push(req.postDataJSON())
    return route.continue()
  })
  const at=s=>page.locator(s)
  const shoot=async part=>{
    if(out)await page.screenshot({path:out+'/'+id+part+'.png',animations:'disabled'})
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'overflow '+id+part)
  }
  try{
    await page.goto(origin+'/?page=research&country=CHN')
    const toggle=at('.localToggle'),upload=at('.csvImport'),demo=at('.localActions button').last()
    await upload.waitFor()
    await at('.studyExamples').waitFor()
    await page.evaluate(()=>document.fonts.ready)
    await shoot('')
    const [ask,card,examples,action]=await Promise.all([at('.studyHome'),at('.localEntry'),at('.studyExamples'),demo].map(n=>n.boundingBox()))
    assert.ok(ask.y+ask.height<=card.y&&card.y+card.height<=examples.y)
    assert.ok(action.y+action.height<=height-(mobile?60:0)&&action.height>=44,JSON.stringify(action))
    assert.equal(await toggle.getAttribute('aria-expanded'),'false')
    assert.equal(await upload.innerText(),lang==='zh'?'导入 CSV':'Import CSV')
    assert.equal(await demo.innerText(),lang==='zh'?'试算示例':'Try example')
    const trigger=el=>mobile?el.tap():el.press('Enter')
    const raw='iso,year,frequency,unit,wage,cpi,jobs\nCHN,2017,annual,%,13.718,4,6'
    if(id!=='phone'){
      const [dialog]=await Promise.all([page.waitForEvent('filechooser'),trigger(upload)])
      await dialog.setFiles({name:'user-test.csv',mimeType:'text/csv',buffer:Buffer.from(raw)})
      await at('.localRows tbody').filter({hasText:'13.718'}).waitFor()
      assert.equal(await at('.localRaw textarea').inputValue(),raw)
      await shoot('-editor')
    }
    assert.equal(requests.length,0)
    await trigger(demo)
    await at('.sampleReading').waitFor()
    assert.match(await at('.sampleReading').innerText(),/1\.94%/)
    assert.equal(requests.length,1)
    assert.equal(requests[0].csv.split('\n').length,25)
    assert.ok(requests[0].csv.split('\n').slice(1).every(row=>row.startsWith('SYN,')))
    assert.ok(!JSON.stringify(requests).includes('13.718'))
    const slider=at('.localReadings:visible input[type=range]')
    await slider.press('ArrowRight')
    assert.match(await at('.sampleReading').innerText(),/2001/)
    await shoot('-example')
    if(id==='phone'){
      await trigger(at('.csvSteps [data-next=pair]'))
      await at('.csvAnalysis output').waitFor()
      assert.match(await at('.csvAnalysis .csvStat').innerText(),/n=24/)
      assert.equal(await at('.localEntry').count(),0)
      await shoot('-pair')
      await trigger(at('.csvAnalysis [data-next=factors]'))
      await at('.csvAnalysis table').waitFor()
      assert.match(await at('.csvAnalysis .csvStat').innerText(),/R²=/)
      assert.equal(await at('.localEntry').count(),0)
      await shoot('-factors')
      await trigger(page.getByRole('button',{name:'Back to inputs'}))
      await at('.sampleReading').waitFor()
    }
    await trigger(demo)
    await at('.localRaw textarea').waitFor()
    await trigger(toggle)
    assert.equal(await toggle.getAttribute('aria-expanded'),'false')
    await trigger(toggle)
    assert.equal(await toggle.getAttribute('aria-expanded'),'true')
    if(id!=='phone')assert.equal(await at('.localRaw textarea').inputValue(),raw)
    assert.equal(requests.length,1)
    assert.deepEqual(errors,[])
    console.log(id,'OK',width,height,'actions end at',action.y+action.height,'synthetic only, editor retained')
  }finally{await page.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  const names=process.argv.slice(3)
  try{for(const name of names.length?names:Object.keys(cases))await check(browser,name)}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
