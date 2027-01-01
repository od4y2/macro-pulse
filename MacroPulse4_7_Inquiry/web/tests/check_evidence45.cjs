// Verify the answer key from independent frozen observations and count
// available actions, without estimating how quickly people find them.
const fs=require('node:fs')
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const [port,file,out]=process.argv.slice(2)
assert(/^\d+$/.test(port)&&+port>1024&&+port<65536&&+port!==5458)
const base='http://127.0.0.1:'+port
const {batch_id,payload}=JSON.parse(fs.readFileSync(file))
async function visit(b,iso,y,width){
  const mobile=width<600
  const values=[]
  const rows=['unemployment_rate','youth_unemployment_rate'].flatMap(id=>[y-1,y].map(n=>{
    const hit=payload.rows.filter(r=>r.country_iso3===iso&&r.indicator_id===id&&r.period.startsWith(String(n))&&Number.isFinite(r.value))
    assert.equal(hit.length,1)
    values.push(hit[0].value)
    return hit[0]
  }))
  const dates=[...new Set(rows.map(r=>r.vintage))]
  assert.equal(dates.length,1)
  const deltas=[1,3].map(i=>+(values[i]-values[i-1]).toFixed(3))
  const c=await b.newContext({serviceWorkers:'block',locale:'zh-CN',hasTouch:mobile,isMobile:mobile,
    viewport:{width,height:mobile?844:900},colorScheme:mobile?'light':'dark',reducedMotion:'reduce'})
  try{
    const p=await c.newPage(),errors=[]
    p.on('pageerror',e=>errors.push(e.message))
    await p.route('**/*',r=>r.request().method()==='GET'&&new URL(r.request().url()).origin===base?r.continue():r.abort())
    p.setDefaultTimeout(7000)
    await p.goto(base+'/?story=jobs&country='+iso+'&year='+y)
    const jump=p.locator('a.storyProof'),proof=p.locator('#story-evidence')
    await jump.waitFor()
    const activate=s=>mobile?s.tap():s.press('Enter')
    assert.equal(await p.locator('script[data-batch]').getAttribute('data-batch'),batch_id)
    const intro=await p.locator('.storyAnswer').first().innerText()
    for(const delta of deltas)assert(intro.includes(Math.abs(delta).toFixed(3)),intro)
    assert(await jump.evaluate(a=>a.getBoundingClientRect().bottom<innerHeight))
    await activate(jump)
    await p.waitForFunction(()=>{const top=document.querySelector('#story-evidence').getBoundingClientRect().top;return top>=0&&top<innerHeight})
    const raw=await proof.locator('table').innerText()
    for(const v of values)assert(raw.includes(v+'%'),raw)
    const text=await proof.innerText()
    for(const r of rows)assert(text.includes(r.source.code)&&text.includes(r.period.slice(0,4)),text)
    assert(!await proof.locator('details').evaluate(n=>n.open))
    await activate(proof.locator('details summary'))
    const data=await proof.locator('details').innerText()
    for(const v of [dates[0],batch_id.slice(0,12),'发布','收录','百分点','方法'])assert(data.includes(v),v+' absent '+data)
    assert.deepEqual(errors,[])
    await p.screenshot({path:out+'/proof-'+iso+'.png',animations:'disabled'})
    console.log(JSON.stringify({iso,end:y,width,values,deltas,vintage:dates[0],steps:['storyProof','calculation & dates'],sources:[...new Set(rows.map(r=>r.source.code))],batch_id}))
  }finally{await c.close()}
}
;(async()=>{
  const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{for(const [iso,y,width] of [['CHN',2023,390],['GBR',2021,1440]]){
    if(process.argv.length>5&&!process.argv.slice(5).includes(iso))continue
    try{await visit(b,iso,y,width)}catch(e){process.exitCode=1;console.error(iso,e.message.slice(0,530),e.stack.split('\n').filter(s=>s.includes('at visit')))}
  }}finally{await b.close()}
})()
