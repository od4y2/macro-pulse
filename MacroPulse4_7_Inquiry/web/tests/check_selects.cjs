// Open the actual popup. selectOption alone never renders a browser picker.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<65536)
const origin='http://127.0.0.1:'+port+'/'
const study='?country=CHN&metric=unemployment_rate&range=10Y&page=research&lab=pair'

async function check(browser,mobile){
  const viewport=mobile?{width:320,height:720}:{width:1470,height:775}
  const context=await browser.newContext({viewport,hasTouch:mobile,isMobile:mobile,serviceWorkers:'block',
    reducedMotion:mobile?'reduce':'no-preference'})
  await context.addInitScript(phone=>{
    localStorage.setItem('macropulse.locale.v1',phone?'en':'zh')
    localStorage.setItem('macropulse.theme.v1',phone?'dark':'light')
  },mobile)
  await context.route('**/*',route=>route.request().method()==='GET'&&route.request().url().startsWith(origin)
    ?route.continue():route.abort())
  const page=await context.newPage()
  page.setDefaultTimeout(25000)
  const at=s=>page.locator(s).first()
  const tap=el=>mobile?el.tap():el.click()
  async function open(selector){
    const field=at(selector)
    await tap(field)
    await page.waitForFunction(s=>{
      const el=document.querySelector(s)
      return el.matches(':open')&&getComputedStyle(el,'::picker(select)').opacity==='1'
    },selector)
    const state=await field.evaluate(el=>{
      const popup=getComputedStyle(el,'::picker(select)')
      const item=el.selectedOptions[0],style=getComputedStyle(item),r=item.getBoundingClientRect()
      return {
        appearance:getComputedStyle(el).appearance,
        motion:parseFloat(popup.transitionDuration)>0,
        inside:r.left>=0&&r.right<=innerWidth+1&&r.top>=-1&&r.bottom<=innerHeight+1,
        noOverflow:document.documentElement.scrollWidth<=innerWidth,
        checked:style.backgroundColor!==popup.backgroundColor&&style.backgroundColor!=='rgba(0, 0, 0, 0)',
      }
    })
    assert.deepEqual(state,{appearance:'base-select',motion:!mobile,inside:true,noOverflow:true,checked:true},selector)
    return field
  }
  async function dismiss(field){
    const original=await field.inputValue()
    await page.keyboard.press('Escape')
    assert.equal(await field.inputValue(),original)
    assert.equal(await field.evaluate(el=>el.matches(':open')),false)
  }
  try{
    await page.goto(origin+study)
    await at('.studySetup').waitFor()
    if(mobile)await at('.mobilePlan').tap()
    const country=await open('#plan-country')
    assert.notEqual(await country.locator('option:checked').evaluate(el=>getComputedStyle(el,'::before').backgroundImage),'none')
    await tap(country.locator('option[value="DEU"]'))
    assert.equal(await country.inputValue(),'DEU')
    assert.equal(await at('#plan-country:open').count(),0)
    await dismiss(await open('#plan-mode'))
    const y=await open('#plan-y')
    await page.keyboard.press('ArrowDown')
    await page.keyboard.press('Enter')
    assert.equal(await y.inputValue(),'unemployment_rate')
    await page.goto(origin+'?country=CHN&metric=unemployment_rate&range=10Y')
    await dismiss(await open('#pair-with'))
    const start=await open('.dateBounds select')
    assert.ok(await start.locator('option:disabled').count())
    await dismiss(start)
    await page.goto(origin+'?daily=1&edition=2026-12-19-122714-40c8d6')
    await dismiss(await open('.issuePicker select'))
    console.log(mobile?'Touch, reduced motion, dark EN':'Mouse, transitions, light ZH','— picker selection, keyboard, cancellation and viewport OK')
  }finally{await context.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{for(const mobile of [false,true])await check(browser,mobile)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
