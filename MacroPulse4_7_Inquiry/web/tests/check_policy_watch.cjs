// Replay a retained edition through the original record and question.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const base='http://127.0.0.1:'+Number(process.argv[2])
const edition='2026-12-20-080010-967c36'

async function check(browser,width){
  const context=await browser.newContext({viewport:{width,height:880}})
  const page=await context.newPage()
  page.setDefaultTimeout(8000)
  const errors=[]
  page.on('pageerror',err=>errors.push(err.message))
  await context.route('**/*',r=>{
    if(new URL(r.request().url()).origin===base&&r.request().method()==='GET')return r.continue()
    errors.push(r.request().url())
    return r.abort()
  })
  const at=s=>page.locator(s)
  const fx='fx:2026-12-18'
  await page.goto(base+'/?'+new URLSearchParams({daily:'1',edition,record:fx}))
  await at('.record .policyJump').click()
  const selector=at('.policyHead select')
  assert.equal(await selector.inputValue(),fx)
  assert.match(await at('.policyList').innerText(),/边界日/)
  if(width===1440){
    const html=await (await context.request.get(base+'/api/daily/download?edition='+edition)).text()
    const section=html.split('<section id="policy-watch"')[1].split('</section>')[0]
    const dates=await selector.locator('option:checked').textContent()
    assert.ok(section.includes(dates.replace(' – ',' 至 ')))
    assert.ok(section.includes(await at('.policyCompare h2').innerText()))
    assert.doesNotMatch(section+await at('.policyWatch').innerText(),/下次核对|还要考虑|还需核对|还需看|再核对/)
    for(const [,target] of section.matchAll(/href="#([^"]+)"/g))assert.ok(html.includes('id="'+target+'"'))
  }
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true)
  if(process.argv[3])await at('.policyWatch').screenshot({path:process.argv[3]+'/policy-'+width+'.png'})
  await at('.policyCompare .policyIdea').click()
  assert.equal(new URL(page.url()).searchParams.get('idea'),'usd-yields')
  await at('.ideaBody .policyJump').click()
  await at('[data-topic="eu-wages"]').click()
  assert.match(await at('.policyAnalysis h2').innerText(),/工资/)
  assert.equal(await at('.policyCompare').count(),0)
  await at('[data-topic="usd-yields"]').click()
  await at('.policyFilters button').filter({hasText:'日本银行'}).click()
  const prior='fx:2026-12-17'
  await selector.selectOption(prior)
  assert.match(await at('.policyDecision').innerText(),/观察期后公布/)
  assert.match(await at('.policyBar').last().innerText(),/−0.005%/)
  await at('.policyCompare .policyOriginal').first().click()
  await at('.record .save').click()
  await at('.record .save[aria-pressed=true]').waitFor()
  await at('.record .researchDaily').first().click()
  await at('.evidenceStudy .evidenceTop a').click()
  await at('.record .save[aria-pressed=true]').waitFor()
  assert.equal(new URL(page.url()).searchParams.get('record'),prior)
  await page.keyboard.press('Escape')
  await at('.policyOriginal:focus').waitFor()
  assert.equal(await selector.inputValue(),prior)
  assert.equal(await at('.policyDecision h3').innerText(),'日本银行')
  assert.deepEqual(errors,[])
  await context.close()
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{
    for(const width of [1440,390])await check(browser,width)
    console.log('Policy watch passed on desktop and mobile')
  }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
