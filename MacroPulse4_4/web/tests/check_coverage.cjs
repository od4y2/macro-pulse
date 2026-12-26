// Local snapshot checks. Separate sources never replace official panel dates.
const assert=require('node:assert/strict')
const {chromium}=require(process.cwd()+'/node_modules/playwright-core')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<65536)
const origin='http://127.0.0.1:'+port+'/'
const out=process.env.MP4_OUTPUT
async function test(browser,name){
  const mobile=['euro','trade','old','board','debt'].includes(name)
  const p=await browser.newPage({viewport:{width:mobile?320:1470,height:mobile?844:775},
    colorScheme:mobile?'dark':'light',hasTouch:mobile,isMobile:mobile,serviceWorkers:'block',reducedMotion:'reduce'})
  const errors=[]
  p.on('pageerror',e=>errors.push(e.message))
  p.setDefaultTimeout(7000)
  const at=s=>p.locator(s)
  const get=q=>p.goto(origin+'?'+q)
  const chart=(country,metric)=>get('country='+country+'&metric='+metric+'&range=10Y')
  const ref=at('.refSeries')
  await p.route('**/*',r=>r.request().url().startsWith(origin)&&r.request().method()==='GET'?r.continue():r.abort())
  if(['euro','old'].includes(name))await p.addInitScript(()=>localStorage.setItem('macropulse.locale.v1','en'))
  try{
    const lead=at('.lead .period')
    if(name==='debt'){
      await get('page=research&guide=1&country=CHN&plan=reference&subject=debt&window=latest')
      const q=at('.debtReference select')
      assert.equal(await q.inputValue(),'2026Q1')
      assert.equal(await at('.debtReference b').innerText(),'29.87%')
      await q.selectOption('2025Q4')
      assert.equal(await at('.debtReference b').innerText(),'29.41%')
      await at('.debtReference').scrollIntoViewIfNeeded()
      assert.equal(await at('.referenceResult').count(),0)
    }else if(name==='board'){
      await get('story=jobs')
      await at('.boardOptions select').first().selectOption('2025-01-01')
      await ref.locator('b').waitFor()
      assert.equal(await at('#cross-USA').count(),0)
      assert.equal(await ref.locator('b').innerText(),'2.6%')
      await ref.scrollIntoViewIfNeeded()
    }else if(name==='old'||name==='trade'){
      const old=name==='old'
      await get('page=research&guide=1&country=CHN&plan=reference&subject='+(old?'population&window=annual&from=1961&through=1961':'imports&window=annual&from=2025&through=2025'))
      const result=at('.referenceResult')
      await result.waitFor()
      assert.match(await result.innerText(),old?/1961[\s\S]+1960/:/1\.482%[\s\S]+5\.365%/)
      assert.match(await at('.referenceSource a').innerText(),old?/WDI/:/IMF.*TM_RPCH/)
      await result.scrollIntoViewIfNeeded()
    }else if(name==='fed'||name==='education'){
      const fed=name==='fed'
      await chart(fed?'USA':'CHN',fed?'policy_rate':'tertiary_enrollment')
      assert.match(await lead.innerText(),fed?/2026.*11/:/2025/)
      assert.match(await at('.reading strong').first().innerText(),fed?/3\.88/:/75\.81/)
    }else{
      const [iso,metric,primary,latest,n]={
        bls:['USA','cpi_inflation',/2024/,'2.6%',0],
        euro:['DEU','policy_rate_international',/1998/,'2.5%',335],
        neet:['CHN','neet_rate',/2000/,'11.229%',21],
      }[name]
      await chart(iso,metric)
      assert.match(await lead.innerText(),primary)
      assert.equal(await ref.locator('b').innerText(),latest)
      assert.equal(await ref.locator('option').count(),n)
      if(n){
        const select=ref.locator('select')
        await select.selectOption(name==='euro'?'2024-01':'2011')
        assert.match(await lead.innerText(),primary)
        if(name==='euro')assert.equal(await ref.locator('b').innerText(),'4.5%')
      }
      await ref.scrollIntoViewIfNeeded()
    }
    if(['board','euro','neet','bls'].includes(name)){
      assert.ok(await ref.isVisible())
      assert.equal(await ref.evaluate(e=>getComputedStyle(e).position),'static')
      await ref.evaluate(e=>e.scrollIntoView({block:'center'}))
    }
    await p.evaluate(()=>document.fonts.ready)
    assert.deepEqual(errors,[])
    assert.deepEqual(await p.evaluate(()=>[document.documentElement,...document.querySelectorAll('.refSeries,.referenceResult,.referencePlan,.referenceSource')].filter(n=>n.scrollWidth>n.clientWidth+1).map(n=>n.className)),[])
    console.log('PASS',name)
  }catch(e){console.error(name,e.message,p.url(),errors);process.exitCode=1}
  finally{
    if(out)await p.screenshot({path:out+'/'+name+'.png'})
    await p.close()
  }
}
;(async()=>{
  const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{for(const name of process.argv.length>3?process.argv.slice(3):['bls','neet','euro','board','trade','old','fed','education','debt'])await test(b,name)}
  finally{await b.close()}
})()
