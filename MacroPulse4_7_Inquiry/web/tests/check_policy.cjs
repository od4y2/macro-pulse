const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const {readFile,mkdir}=require('node:fs/promises')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<=65535)
const site='http://127.0.0.1:'+port
const url=site+'/?page=research&guide=1&policy='
async function check(browser,width){
  const p=await browser.newPage({viewport:{width,height:900},hasTouch:width<500,serviceWorkers:'block'})
  p.setDefaultTimeout(8000)
  const errors=[]
  p.on('pageerror',e=>errors.push(e.message))
  await p.route('**/*',route=>{
    const target=new URL(route.request().url())
    if(target.origin===site||target.protocol==='blob:'||target.protocol==='data:')return route.continue()
    errors.push(target.origin)
    return route.abort()
  })
  const at=s=>p.locator(s)
  await p.goto(url+'clean')
  await at('.policyEstimates').waitFor()
  if(width<500){
    await at('.languageSwitch [lang=en]').click()
    await at('.themeSwitch').click()
  }
  assert.match(await at('.policyStudy').innerText(),/合成数据|Synthetic observations/)
  await p.evaluate(()=>document.fonts.ready)
  assert.ok(await at('.policyResultsHead').evaluate(el=>el.scrollHeight<=el.clientHeight+1))
  await at('.policyResults').screenshot({path:'../logs/mp3/C-policy-'+width+'.png'})
  const fits=()=>p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)
  assert.ok(await fits())
  const pending=p.waitForEvent('download')
  await at('.policyExport').click()
  const result=JSON.parse(await readFile(await (await pending).path(),'utf8'))
  assert.equal(result.synthetic,true)
  assert.equal(result.panel.length,144)
  assert.ok(Math.abs(result.primary.estimate-3)<1e-9)
  assert.ok(Math.abs(result.alternative.estimate-3)<1e-9)
  assert.ok(Math.abs(result.placebo.estimate)<1e-9)
  await at('.policySave').click()
  await at('.policyStored').click()
  await at('.factorArchive pre').waitFor()
  assert.deepEqual(JSON.parse(await at('.factorArchive pre').innerText()),result)
  await at('.policyCompute').click()
  await at('.policyEstimates').waitFor()
  for(const name of ['missing','contaminated','staggered','few','anticipation','spillover','shock','incomplete']){
    const received=p.waitForResponse(r=>r.url()===site+'/api/research?policy='+name)
    await at('.policyCase').selectOption(name)
    const data=await (await received).json()
    assert.equal(data.status,'descriptive')
    assert.equal(data.primary,null)
    if(name==='missing')assert.equal(data.controls,0)
    await at('.policyMissing').waitFor()
    assert.equal(await at('.policyEstimates').count(),0)
    assert.ok(await fits(),name+' overflow')
  }
  await p.goto(url+'clean&country=USA')
  await at('[role=alert]').first().waitFor()
  assert.equal(await at('.policyResults').count(),0)
  assert.deepEqual(errors,[])
  await p.close()
}
;(async()=>{
  await mkdir('../logs/mp3',{recursive:true})
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{for(const width of [1440,390])await check(browser,width)}
  finally{await browser.close()}
  console.log('Synthetic policy prototype, arithmetic, eight rejections, saved case, rerun, export, bilingual layouts OK')
})().catch(e=>{console.error(e);process.exitCode=1})
