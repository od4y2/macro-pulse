// Run against the isolated, frozen public fixture. Browser storage is ephemeral.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const path=require('node:path')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<65536,'Supply a loopback port')
const origin='http://127.0.0.1:'+port

async function check(browser){
  const page=await browser.newPage({viewport:{width:390,height:844},hasTouch:true,locale:'zh-CN',
    reducedMotion:'reduce',serviceWorkers:'block'})
  page.setDefaultTimeout(6500)
  const errors=[],leaks=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.route('**/*',route=>{
    const request=route.request(),url=new URL(request.url())
    if(/synthetic-only|version-(A|B)/.test(request.url()+(request.postData()??'')))leaks.push(url.pathname)
    return url.origin===origin?route.continue():route.abort()
  })
  const tools=page.locator('.localTools')
  const study=tools.locator('.localStudy')
  const open=()=>tools.locator('.localToggle').tap()
  const button=name=>study.getByRole('button',{name,exact:true})
  const control=(label,tag='select')=>study.locator('label').filter({hasText:new RegExp('^'+label)}).locator(tag)
  const versions=control('已存版本')
  const output=study.locator('output')
  async function calculate(action='确认并复算'){
    const [response]=await Promise.all([
      page.waitForResponse(r=>r.url()===origin+'/api/personal'&&r.request().method()==='POST'),
      button(action).tap()
    ])
    assert.equal(response.status(),200)
    const result=await response.json()
    await button(action).waitFor()
    return {result,request:response.request()}
  }
  async function save(name){
    await control('模型名称','input').fill(name)
    await button('保存本机副本').tap()
    await study.locator('[role=status]').filter({hasText:'已保存'}).waitFor()
    return versions.inputValue()
  }
  try{
    const [overview]=await Promise.all([
      page.waitForResponse(r=>new URL(r.url()).pathname==='/api/overview'&&r.ok()),
      page.goto(origin+'/?page=research&country=JPN')
    ])
    const snapshot=await overview.json()
    assert.equal(snapshot.frozen,true,'Use the frozen candidate, not a live service')
    const prices=snapshot.economies.find(e=>e.iso==='JPN').cards.find(c=>c.indicator_id==='cpi_inflation')
    const cpi=prices.points.find(r=>r.period==='2023-01-01').value
    assert.ok(Number.isFinite(cpi))
    await open()
    const raw='备注,薪资,地区,年度\n"synthetic-only, A",5,JPN,2023\nB,4,JPN,2022'
    const csv=study.locator('textarea')
    await csv.fill(raw)
    for(const [field,value] of Object.entries({'经济体':'2','观测年':'3','频率':'-1','单位':'-1','工资增速':'1','CPI 增速':'-3','失业率':'-3'})){
      await control(field).selectOption(value)
    }
    await control('起年','input').fill('2023')
    const first=await calculate()
    assert.equal(first.request.headers()['x-macropulse-batch'],snapshot.batch_id)
    assert.equal(first.request.postDataJSON().csv,'iso,year,frequency,unit,wage,cpi,jobs\nJPN,2023,annual,%,5,,\nJPN,2022,annual,%,4,,')
    assert.equal(first.result.batch,snapshot.batch_id)
    assert.equal(first.result.iso,'JPN')
    assert.equal(first.result.data[2023].cpi,cpi)
    assert.equal(first.result.official.cpi[2023].code,'FP.CPI.TOTL.ZG')
    const real=100*(1.05/(1+cpi/100)-1)
    assert.ok(Math.abs(first.result.points[0][2]-real)<1e-10)
    const reading=await output.innerText()
    assert.match(reading,/^2023 .*实际工资增速/)
    assert.ok(reading.includes(String(first.result.points[0][2])))
    const keyA=await save('version-A')

    await control('派生公式').selectOption('blend')
    await control('A 权重','input').fill('30')
    const second=await calculate()
    assert.ok(Math.abs(second.result.points[0][2]-(1.5+0.7*cpi))<1e-10)
    const keyB=await save('version-B')
    assert.notEqual(keyA,keyB)

    // A mixed-country edit must not attach the page's JPN prices to DEU.
    await csv.fill(raw.replace('JPN,2022','DEU,2022'))
    assert.equal((await calculate()).result.error,'iso')
    await study.locator('[role=status]').filter({hasText:'同一三位大写经济体代码'}).waitFor()
    assert.equal(await output.count(),0)
    assert.ok(await button('保存本机副本').isDisabled())

    await page.reload()
    await open()
    await versions.waitFor()
    const titles=await versions.locator('option').allTextContents()
    assert.equal(titles.length,2)
    assert.ok(titles.some(t=>t.startsWith('version-A'))&&titles.some(t=>t.startsWith('version-B')))
    await versions.selectOption(keyA)
    const reopened=await calculate('重开副本')
    assert.deepEqual(reopened.result,first.result)
    await study.locator('[role=status]').filter({hasText:'已复算并核对'}).waitFor()
    assert.equal(await output.innerText(),reading)
    assert.equal(await csv.inputValue(),raw)
    assert.equal(await control('CPI 增速').inputValue(),'-3')
    assert.equal(await control('派生公式').inputValue(),'real')
    assert.equal(await control('模型名称','input').inputValue(),'version-A')

    // An explicitly reopened copy must use its saved mappings and checked points.
    await study.locator('[data-next=pair]').tap()
    await page.locator('.csvAnalysis .csvStat').waitFor()
    assert.equal(await page.locator('.csvImport').count(),0)
    assert.ok((await page.locator('.csvAnalysis small').innerText()).includes(first.result.input))
    await page.locator('.csvBar > button').first().tap()
    assert.equal(await versions.inputValue(),keyA)
    assert.equal(await control('CPI 增速').inputValue(),'-3')
    assert.equal(await csv.inputValue(),raw)

    const coverage=tools.locator('details.mpNotes')
    await coverage.locator('summary').tap()
    const [annual]=await Promise.all([
      page.waitForResponse(r=>{
        const u=new URL(r.url())
        return u.pathname==='/api/inventory'&&u.searchParams.get('year')==='2023'&&u.searchParams.get('country')==='JPN'
      }),
      coverage.locator('select').selectOption('2023')
    ])
    const record=(await annual.json()).find(r=>r.key==='cpi_inflation')
    assert.equal(record.last.value,cpi)
    assert.equal(record.last.period,'2023-01-01')
    await coverage.locator('p').filter({hasText:String(cpi)}).waitFor()
    for(const [subject,expected] of [['population','124516650'],['incomeTax','22052957']]){
      const link=coverage.locator('.supplement a[href*="subject='+subject+'"]')
      const text=await link.innerText()
      assert.ok(text.includes('2023')&&text.includes(expected),text)
      assert.match(text,/较上年\s*·\s*-?[\d.]+%/)
      const query=new URL(await link.getAttribute('href'),origin).searchParams
      assert.deepEqual(['country','from','through'].map(k=>query.get(k)),['JPN','2023','2023'])
    }
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    assert.deepEqual(leaks,[])
    assert.deepEqual(errors,[])
    if(process.env.MP4_OUTPUT)await page.screenshot({path:path.join(process.env.MP4_OUTPUT,'models390.png'),fullPage:true})
    console.log('models ok',snapshot.batch_id.slice(0,12),{cpi,real,versions:titles.length})
  }finally{await page.close()}
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{await check(browser)}finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
