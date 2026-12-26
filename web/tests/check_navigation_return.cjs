// Verify the selected destination after Enter, not just the suggested label.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<65536)
const base='http://127.0.0.1:'+port+'/'
const terms=[
  ['日本 CPI',{"country":"JPN","metric":"cpi_inflation"}],
  ['CPI 日本',{"country":"JPN","metric":"cpi_inflation"}],
  ['ＪＰＮ　ＣＰＩ',{"country":"JPN","metric":"cpi_inflation"}],
  ['美国 GDP 增速',{"country":"USA","metric":"gdp_real_growth"}],
  ['中国利率',{"country":"CHN","metric":"policy_rate_international"}],
  ['巴西通胀',{"country":"BRA","metric":"cpi_inflation"}],
  ['日本 物价',{"country":"JPN","metric":"cpi_inflation"}],
  ['美国失业率',{"country":"USA","metric":"unemployment_rate"}],
  ['美国 青年失业率',{"country":"USA","metric":"youth_unemployment_rate"}],
  ['美国 失业',{"country":"USA","metric":"unemployment_rate"}],
  ['德国 通货膨胀',{"country":"DEU","metric":"cpi_inflation"}],
  ['美国 GDP',{"country":"USA","metric":"gdp_real_growth"}],
  ['US CPI',{"country":"USA","metric":"cpi_inflation"}],
  ['Japan inflation',{"country":"JPN","metric":"cpi_inflation"}],
  ['日本 通胀率',{"country":"JPN","metric":"cpi_inflation"}],
  ['日本 FP.CPI.TOTL.ZG',{"country":"JPN","metric":"cpi_inflation"}],
  ['我的判断',{"journal":"1"}],
  ['研究室',{"page":"research"}],
  ['数据探索',{"page":"overview"}],
  ['我的工作台',{"panel":"desk"}],
  ['复核 ZIP',{"review":"1"}],
  ['报告下载',{"review":"1"}],
  ['国家概况',{"page":"country"}],
  ['AI 简报',{"page":"briefing"}],
  ['跨国比较',{"page":"comparison"}],
  ['收藏',{"panel":"desk"}],
  ['日报',{"daily":"1"}],
  ['PDF',{"review":"1"}],
]

async function check(browser){
  const ctx=await browser.newContext({locale:'zh-CN',viewport:{width:1440,height:900},serviceWorkers:'block'})
  try{
    const errors=[]
    await ctx.route('**/*',r=>{
      if(r.request().method()==='GET'&&r.request().url().startsWith(base))return r.continue()
      errors.push('Unexpected navigation')
      return r.abort()
    })
    const page=await ctx.newPage()
    page.setDefaultTimeout(8000)
    page.on('pageerror',e=>errors.push(e.message))
    page.on('download',()=>errors.push('Search initiated a download'))
    const at=s=>page.locator(s).first()
    const close=()=>at('dialog').waitFor({state:'detached'})
    const open=async(text)=>{
      await page.keyboard.press('Control+k')
      const box=at('dialog.search input')
      await box.fill(text)
      await box.press('Enter')
      await close()
    }
    const read=()=>new URL(page.url()).searchParams
    const start=base+'?page=overview&country=USA&metric=gdp_real_growth&range=5Y'
    for(const [query,result] of terms){
      await page.goto(start)
      await at('.lead .plot').waitFor()
      await page.keyboard.press('Control+k')
      const box=at('dialog.search input')
      await box.fill(query)
      await box.press('Enter')
      await at('dialog.search').waitFor({state:'detached'})
      for(const [name,value] of Object.entries(result)){
        const actual=read().get(name)
        assert.equal(actual??(name==='page'?'overview':null),value,query)
      }
      if(result.metric)await at('.lead .plot').waitFor()
      if(result.review)await at('#review-report input[type=file]').waitFor({state:'attached'})
      if(result.panel)await at('.deskNav').waitFor()
      console.log('PASS',query)
    }
    await page.goto(base+'?page=research&country=JPN&lab=pair')
    await at('#study-save').waitFor()
    const study=page.url()
    await at('.studyJumps .getReport').filter({hasText:'下载 PDF 报告'}).waitFor()
    await at('#study-fields .adjust').click()
    await at('#study-fields input[type=number]').fill('1')
    await at('.studyJumps .getReport').filter({hasText:'查看上次报告'}).click()
    await at('#study-save:focus').waitFor()
    await open('PDF')
    await at('#study-save:focus').waitFor()
    await at('.pendingReport').waitFor()
    assert.equal(page.url(),study)
    await at('.labMenu [data-lab=ask]').click()
    await at('.studyHome input').fill('保留此处未提交输入')
    await page.keyboard.press('Control+k')
    await at('dialog.search input').waitFor()
    await page.keyboard.press('Control+k')
    await close()
    assert.equal(await at('.studyHome input').inputValue(),'保留此处未提交输入')
    await at('.labMenu [data-lab=pair]').click()
    await at('.pendingReport').waitFor()
    assert.equal(await at('#study-fields input[type=number]').inputValue(),'1')
    await page.setViewportSize({width:390,height:844})
    await page.goto(base+'?page=country&country=JPN&metric=cpi_inflation&range=5Y')
    await at('.countryLead select').selectOption('DEU')
    await at('.dataModes [data-view=comparison]').click()
    await at('.cmp-toggle[aria-controls=cmp-countries][aria-expanded=false]').click()
    await at('#cmp-countries').getByRole('button',{name:'ZAF 南非',exact:true}).click()
    await at('.cmp-chart').waitFor()
    const before=page.url()
    for(const [button,modal] of [['header .mobile.icon','dialog.nav'],['header .search','dialog.search']]){
      const trigger=at(button)
      await trigger.focus()
      await trigger.click()
      await at(modal).waitFor()
      await page.goBack()
      await close()
      assert.equal(page.url(),before)
      assert.ok(await trigger.evaluate(e=>document.activeElement===e),button)
      await page.goForward()
      await at(modal).waitFor()
      await page.keyboard.press('Escape')
      await close()
      assert.equal(page.url(),before)
      assert.deepEqual(await page.locator('.cmp section:first-child .cmp-pills [aria-pressed=true]').allTextContents(),['DEU','JPN','ZAF'])
      await trigger.click()
      await at(modal).waitFor()
      await page.goBack()
      await close()
      assert.equal(page.url(),before)
      await page.goBack()
      await at('.countryLead select').waitFor()
      assert.equal(await at('.countryLead select').inputValue(),'DEU')
      await page.goForward()
      await at('.cmp-chart').waitFor()
      await close()
      assert.equal(page.url(),before)
    }
    await open('美国失业率')
    assert.equal(read().get('country'),'USA')
    await page.goBack()
    await at('.cmp-chart').waitFor()
    assert.equal(page.url(),before)
    await close()
    await page.goBack()
    await at('.countryLead select').waitFor()
    assert.equal(await at('.countryLead select').inputValue(),'DEU')
    assert.deepEqual(errors,[])
    console.log('E13, E15: 28 destinations, report focus, pending settings, Back and Forward, preserved draft and comparison')
  }finally{await ctx.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{await check(browser)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
