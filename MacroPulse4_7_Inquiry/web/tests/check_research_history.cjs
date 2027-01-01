// Real same-origin concurrent saves in two ephemeral tabs. Only the final
// revision response is a fixture, explicitly derived from the same-cutoff run.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<65536)
const origin='http://127.0.0.1:'+port
const entry=origin+'/?page=research&guide=1&country=USA&laborYear=2023&laborMethod=1'
const key='macropulse.personal.desk.v2'
const saved=page=>page.evaluate(k=>JSON.parse(localStorage.getItem(k)).research,key)
const saveButton=page=>page.locator('.guideResult .labActions button').filter({hasText:/保存研究方案|已保存此版本|Save study setup|Version saved/})
const waitSaved=page=>page.locator('.guideResult .labActions [role=status]').filter({hasText:/已保存|Saved to/}).waitFor()
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{
    const context=await browser.newContext({serviceWorkers:'block',locale:'zh-CN'})
    const errors=[]
    let revise=false
    await context.route('**/*',async route=>{
      const url=new URL(route.request().url())
      if(url.origin!==origin||url.href.includes('PRIVATE')){
        errors.push(url.href)
        return route.abort()
      }
      if(revise&&url.pathname==='/api/labor'){
        assert.equal(url.searchParams.get('year'),'2023')
        assert.equal(url.searchParams.get('country'),'USA')
        const response=await route.fetch()
        const body=await response.json()
        body.insights.facts['u.2023']+=0.5
        return route.fulfill({response,json:body})
      }
      return route.continue()
    })
    const pages=await Promise.all([context.newPage(),context.newPage()])
    const [page,other]=pages
    await Promise.all(pages.map(async p=>{
      p.on('pageerror',e=>errors.push(e.message))
      p.setDefaultTimeout(14000)
      await p.goto(entry)
      await saveButton(p).waitFor()
    }))
    await Promise.all(pages.map(p=>saveButton(p).evaluate(el=>el.click())))
    await Promise.all(pages.map(waitSaved))
    const all=await saved(page)
    assert.equal(all.length,1)
    const [initial]=all
    assert.equal(initial.analysis.snapshot.rules,'jobs-1')
    assert.equal(initial.analysis.snapshot.end,2023)
    await other.reload()
    await waitSaved(other)
    const switcher=other.getByRole('button',{name:'English',exact:true}).first()
    await switcher.click()
    await waitSaved(other)
    assert.equal(await saveButton(other).isDisabled(),true)
    await page.goto(origin+'/?page=overview&panel=desk')
    await page.locator('.deskNav button').nth(2).click()
    const study=page.locator('details.deskRow').filter({hasText:'USA'}).first()
    await study.locator('> summary').click()
    await study.getByRole('button',{name:/重命名|Rename/}).click()
    await study.locator('input[name=name]').fill('PRIVATE-TITLE')
    await study.getByRole('button',{name:/保存名称|Save name/}).click()
    await study.locator('> summary').filter({hasText:'PRIVATE-TITLE'}).waitFor()
    await study.getByRole('button',{name:/移除|Remove/}).click()
    await other.locator('.guideResult .labActions button').filter({hasText:/保存研究方案|Save study setup/}).waitFor()
    await page.locator('.deskUndo button').click()
    await waitSaved(other)
    const [restored]=await saved(page)
    assert.deepEqual(restored,{...initial,name:'PRIVATE-TITLE'})
    const renamed=page.locator('details.deskRow').filter({hasText:'PRIVATE-TITLE'})
    await renamed.locator('> summary').click()
    const check=renamed.getByRole('button',{name:/按原截止年复算|Recheck original cutoff/})
    await check.click()
    await renamed.getByText(/原值未变|No change in values/).waitFor()
    await renamed.getByRole('button',{name:/收起复算|Close comparison/}).click()
    revise=true
    await check.click()
    await renamed.getByText(/历史值修订|Historical revision/).waitFor()
    assert.deepEqual(await saved(page),[restored])
    assert.deepEqual(errors,[])
    console.log('Labor: two tabs, language switch, rename, remove/undo, exact cutoff, simulated revision. Original retained.')
  }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
