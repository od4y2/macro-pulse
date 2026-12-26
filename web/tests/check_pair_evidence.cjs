// C01–04. Use an isolated fixed-snapshot server and a disposable profile.
const assert=require('node:assert/strict')
const {readFileSync}=require('node:fs')
const {chromium}=require('playwright-core')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<=65535)
const origin='http://127.0.0.1:'+port
async function journey(browser){
  const context=await browser.newContext({viewport:{width:390,height:844},serviceWorkers:'block'})
  const errors=[]
  const page=await context.newPage()
  page.setDefaultTimeout(18000)
  page.on('pageerror',e=>errors.push(e.message))
  await context.route('**/*',route=>{
    const req=route.request()
    const url=new URL(req.url())
    if(url.origin===origin&&(req.method()==='GET'||url.pathname==='/api/review'))return route.continue()
    errors.push(url.pathname)
    return route.abort()
  })
  const at=s=>page.locator(s)
  const fit=at('.labFit .pairedInsights')
  const audit=fit.locator('.pairAudit')
  const role=(root,name)=>root.getByRole('button',{name,exact:true})
  const download=async button=>{
    const [file]=await Promise.all([page.waitForEvent('download',{timeout:47000}),button.click()])
    return readFileSync(await file.path()).toString()
  }
  async function layout(){
    for(const width of [320,390,768,1440]){
      await page.setViewportSize({width,height:844})
      await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
      assert.deepEqual(await page.evaluate(()=>[document.documentElement,...document.querySelectorAll('.pairAudit,.checkedRun,.checkedRun select')]
        .filter(node=>node.clientWidth&&node.scrollWidth>node.clientWidth+3).map(node=>node.className||node.tagName)),[],String(width))
    }
  }
  async function open(country,options={}){
    const query=new URLSearchParams({page:'research',country,opt_study:JSON.stringify({
      mode:'time_series',x:'unemployment_rate',y:'cpi_inflation',tx:'level',ty:'level',lag:'0',annual:'',...options,
    })})
    const [response]=await Promise.all([page.waitForResponse(res=>new URL(res.url()).pathname==='/api/research'),page.goto(origin+'/?'+query)])
    await fit.locator(':scope > details > summary').click()
    await audit.waitFor()
    return response.json()
  }
  const data=await open('CHN')
  assert.equal(data.evidence.all.n,35,'Use the fixed A00 snapshot')
  for(const [view,count] of [['all','10/35'],['later',null],['marked','13/32']]){
    await fit.locator('[data-check='+view+']').click()
    if(count)assert.ok((await audit.locator('.pairContrary').innerText()).includes(count))
    else assert.equal(await audit.locator('.pairContrary,.pairTrial').count(),0)
    if(view==='marked'){
      assert.match(await audit.locator('.pairTrial').innerText(),/1992.*32 → 31.*-0.209 → -0.058/)
      const csv=await download(role(page,'下载图中配对 CSV'))
      const [header,...rows]=csv.trim().split(/\r?\n/)
      assert.equal(rows.length,32)
      assert.ok(header.includes('x_aggregation_n,y_aggregation_n,view,full_sample_id'))
      assert.ok(rows.every(line=>line.endsWith(',marked,'+data.sampleId)&&!line.match(/199[345]-01-01/)))
      await layout()
    }
  }
  await page.goto(origin+'/?page=research&review=1')
  await at('.reviewLab input[type=file]').first().setInputFiles({name:'fixed.zip',mimeType:'application/zip',buffer:Buffer.from(data.downloads['research.zip'],'base64')})
  await role(page,'复核原结果').click()
  const run=at('.checkedRun')
  const choose=run.locator('select')
  assert.equal(await choose.inputValue(),'all')
  await run.locator('summary').filter({hasText:'复核图中证据'}).click()
  assert.match(await run.locator('.pairContrary').innerText(),/10\/35/)
  await choose.selectOption('marked')
  assert.match(await run.locator('.pairContrary').innerText(),/13\/32/)
  assert.match(await run.locator('.pairTrial').innerText(),/1992.*32 → 31.*-0.209 → -0.058/)
  const html=await download(run.getByRole('button',{name:/HTML/}))
  assert.match(html,/13\/32/)
  assert.equal(html.split('<details class="records">')[1].split('</details>')[0].match(/<td>CHN<\/td>/g).length,32)
  await layout()
  await choose.selectOption('later')
  assert.equal(await run.locator('.pairContrary,.pairTrial').count(),0)
  console.log('China full, later, marked, CSV, ZIP rebound and HTML passed')
  const mixed=await open('USA',{x:'policy_rate',annual:'1'})
  const coverage=await audit.locator('.pairMembers').innerText()
  assert.ok(coverage.includes('12 个月齐全'))
  assert.equal(coverage.match(/\/12\)/g).length,mixed.points.length)
  for(const p of mixed.points)assert.ok(coverage.includes(p.x_period.slice(0,4)+' ('+p.x_aggregation_n+'/12)'))
  await layout()
  const growth=await open('USA',{x:'gdp_real_growth',y:'unemployment_rate'})
  for(const view of ['all','marked','later']){
    await fit.locator('[data-check='+view+']').click()
    const pace=await audit.locator('.pairPace').innerText()
    const report=growth.evidence[view].pace
    for(const years of [report.slower.years,report.steady.years,report.nonpositive])assert.ok(pace.includes('n = '+years.length+' · '+years.join('、')))
  }
  await layout()
  assert.deepEqual(errors,[])
  console.log('US monthly coverage and visible GDP groups passed at 320, 390, 768 and 1440')
  await context.close()
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{await journey(browser)}finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
