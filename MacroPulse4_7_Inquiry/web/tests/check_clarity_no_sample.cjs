// Verify the final zero-opportunity qualification. No synthetic private records are written.
const {chromium}=require('playwright-core')
const path=require('node:path')
const assert=require('node:assert/strict')
const port=+process.argv[2]
assert(port>=5460&&port<65536)
const url='http://127.0.0.1:'+port
const folder=path.resolve(__dirname,'../../../evidence/MP4/4.5/clarity-001/cases/records')
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{
    for(const lang of ['zh','en']){
      const context=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true,serviceWorkers:'block'})
      await context.route('**/*',r=>new URL(r.request().url()).origin===url&&r.request().method()==='GET'?r.continue():r.abort())
      const p=await context.newPage()
      p.setDefaultTimeout(7000)
      await p.addInitScript(l=>{
        localStorage.setItem('macropulse.locale.v1',l)
        localStorage.setItem('macropulse.theme.v1',l==='en'?'dark':'light')
      },lang)
      await p.goto(url+'/?story=rates&country=CHN&year=2023')
      await p.locator('.studySave').click()
      const dialog=p.locator('.jCompose')
      const text=await dialog.innerText()
      const line=text.split('\n').find(s=>s.includes(lang==='zh'?'无符合条件的样本':'No qualifying observations'))
      assert(line&&line.includes('4/7')&&!line.includes('0/0'),line)
      assert.equal(await dialog.locator('[name=view]').inputValue(),'')
      await p.screenshot({path:path.join(folder,'no-hikes-'+lang+'-'+port+'.png')})
      await dialog.getByRole('button',{name:lang==='zh'?'取消':'Cancel',exact:true}).click()
      assert.equal(await p.evaluate(()=>localStorage.getItem('macropulse.personal.studies.v1')),null)
      console.log('PASS',port,browser.version(),lang,line)
      await context.close()
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
