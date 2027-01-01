// Compare every card in the active local snapshot against actual rendered states.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const url='http://127.0.0.1:'+Number(process.argv[2]??5173)+'/'
async function run(browser){
  const page=await browser.newPage({viewport:{width:320,height:640}})
  const data=await (await page.request.get(url+'overview.json')).json()
  let count=0,unavailable=0
  page.setDefaultTimeout(4000)
  const warnings=[]
  page.on('pageerror',err=>warnings.push(err.message))
  await page.goto(url)
  await page.getByRole('button',{name:'English',exact:true}).click()
  await page.locator('.plot svg').waitFor()
  await page.evaluate(()=>document.fonts.ready)
  for(const economy of data.economies){
    await page.locator('h1 button').click()
    await page.locator('dialog input').fill(economy.iso)
    await page.keyboard.press('Enter')
    await page.locator('dialog').waitFor({state:'detached'})
    assert.equal(await page.locator('h1').innerText(),economy.name)
    for(const card of economy.cards){
      const l=card.latest
      if(!l){
        assert.ok(await page.getByRole('button',{name:card.title+' unavailable'}).isDisabled())
        unavailable++
        continue
      }
      const focus=page.getByRole('button',{name:'Focus '+card.title})
      if(await focus.count())await focus.click()
      const lead=page.locator('.lead')
      assert.equal(await lead.getAttribute('aria-label'),card.title)
      assert.equal(await lead.locator('.reading strong').innerText(),l.value_display+'%')
      assert.ok((await lead.locator('.period').innerText()).includes(l.period.slice(0,4)))
      if(card.change)assert.equal((await lead.locator('.delta .change').innerText()).replace('−','-'),card.change.change_display)
      for(const name of ['5Y','10Y','All']){
        await page.getByRole('button',{name,exact:true}).click()
        await page.locator('.plot svg .endLabel').waitFor()
        const issues=await page.evaluate(()=>{
          const els=document.querySelectorAll('.tile,.row,.countryBar,.lead,.tileDetail,.leadFoot,.period,.reading')
          const cut=[...els].filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>e.className)
          const root=document.querySelector('.plot').getBoundingClientRect()
          const bounds=[...document.querySelectorAll('.plot text')].map(t=>t.getBoundingClientRect())
          for(const [i,b] of bounds.entries()){
            if(b.left<root.left-1||b.right>root.right+1)cut.push([document.querySelectorAll('.plot text')[i].textContent,Math.round(b.left-root.left),Math.round(root.right-b.right)])
          }
          if(document.documentElement.scrollWidth>innerWidth)cut.push('page')
          return cut
        })
        if(issues.length) warnings.push([economy.iso,card.indicator_id,name,issues])
        count++
      }
    }
  }
  console.log(count,'country / indicator / range combinations,',unavailable,'explicit unavailable cards,',warnings.length,'warnings')
  assert.deepEqual(warnings.slice(0,5),[])
}
;(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
 try{await run(browser)}finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1})
