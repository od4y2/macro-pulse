const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const base='http://127.0.0.1:'+Number(process.argv[2]??5174)
async function check(browser){
  const p=await browser.newPage({viewport:{width:320,height:640}})
  p.setDefaultTimeout(7000)
  const issues=[]
  let count=0, missing=0
  p.on('pageerror',err=>issues.push(err.message))
  const at=s=>p.locator(s)
  const data=await (await p.request.get(base+'/api/overview')).json()
  await p.goto(base+'/?page=overview')
  await p.getByRole('button',{name:'English',exact:true}).click()
  await at('.plot svg').waitFor()
  await p.evaluate(()=>document.fonts.ready)
  for(const e of data.economies){
    await at('h1 button').click()
    await at('dialog input').fill(e.iso)
    await p.keyboard.press('Enter')
    await at('dialog').waitFor({state:'detached'})
    assert.equal(await at('h1').innerText(),e.name)
    const all=at('button.metricAll')
    for(const [index,c] of e.cards.entries()){
      await all.click()
      await at('.metricLibrary').waitFor()
      if(index===0){
        const ids=await at('.metricLibrary button[data-metric]').evaluateAll(els=>els.map(el=>el.dataset.metric))
        assert.deepEqual(ids.sort(),e.cards.map(card=>card.indicator_id).sort())
      }
      await at('.metricLibrary button[data-metric="'+c.indicator_id+'"]').click()
      assert.equal(await all.getAttribute('aria-expanded'),'false')
      assert.equal(await at('.metricQuick button[aria-pressed=true]').getAttribute('data-metric'),c.indicator_id)
      if(c.indicator_id==='gdp_real_growth'){
        const hasData=id=>e.cards.find(card=>card.indicator_id===id)?.latest
        const expected=!hasData('policy_rate') && hasData('policy_rate_international')?'policy_rate_international':'policy_rate'
        assert.equal(await at('.metricQuick button').last().getAttribute('data-metric'),expected)
      }
      if(!c.latest){
        await at('.notice').filter({hasText:'unavailable'}).waitFor()
        missing++
        continue
      }
      await at('.lead .plot svg').waitFor()
      assert.equal(await at('.lead').getAttribute('aria-label'),c.title)
      assert.ok((await at('.period').innerText()).includes(c.latest.period.slice(0,4)))
      if(c.latest.unit.startsWith('percent'))assert.equal(await at('.reading strong').innerText(),c.latest.value_display+'%')
      else assert.ok(!(await at('.reading strong').innerText()).includes('%'))
      for(const name of ['5Y','10Y','All']){
        await at('.interval button:text-is("'+name+'")').click()
        await at('.plot svg .endLabel').waitFor()
        const cuts=await p.evaluate(()=>{
          const issues=[...document.querySelectorAll('.metricChoice,.metricQuick button,.tile,.row,.countryBar,.lead,.tileDetail,.leadFoot,.period,.reading')].filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>e.className)
          const plot=document.querySelector('.plot').getBoundingClientRect()
          for(const label of document.querySelectorAll('.plot text')){
            const b=label.getBoundingClientRect()
            if(b.left<plot.left-1 || b.right>plot.right+1)issues.push(label.textContent)
          }
          if(document.documentElement.scrollWidth>innerWidth)issues.push('page')
          return issues
        })
        if(cuts.length)issues.push([e.iso,c.indicator_id,name,cuts])
        count++
      }
    }
  }
  console.log(count,'indicator windows',missing,'explicit missing',issues.length,'warnings')
  assert.deepEqual(issues.slice(0,6),[])
}
;(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
 try{await check(browser)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
