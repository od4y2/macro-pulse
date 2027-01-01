// Same-batch pixel checks for controls outside the redesigned studies.
// The global rule list deliberately changes. See the visual change register.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const {createHash}=require('node:crypto')
const fs=require('node:fs/promises')
const [oldPort,newPort,output,...only]=process.argv.slice(2)
for(const port of [oldPort,newPort])assert.ok(/^\d+$/.test(port)&&Number(port)>1024&&Number(port)<=65535)
const sha=b=>createHash('sha256').update(b).digest('hex')
const routes=[
  ['home',390,'','.storyAnswer'],
  ['prices',320,'?story=prices&country=DEU&year=2020&topicEnd=2022','.topicBand'],
  ['mean',390,'?page=comparison&country=CHN&peer=JPN&metric=cpi_inflation&cmp_from=2016&cmp_through=2025&mp_v=1&mp_goal=mean&mp_time=calendar','#cmp-finding'],
  ['okun',1440,'?page=research&guide=1&country=DEU&okun=run&start=2015&end=2025','.okunStudy .saveFinding'],
  ['daily',390,'?daily=1','.dailyPublicChanges'],
  ['desk',1440,'?page=overview&panel=desk&country=USA','.deskNav [data-tab=alerts]'],
  ['journal',320,'?page=research&journal=1','.localTransfer summary'],
]
async function capture(b,[name,width,query,target],port){
  const origin='http://127.0.0.1:'+port
  const c=await b.newContext({serviceWorkers:'block',reducedMotion:'reduce',locale:'zh-CN',
    viewport:{width,height:width===1440?900:844},isMobile:width<600,hasTouch:width<600,colorScheme:width===320?'dark':'light'})
  try{
    const p=await c.newPage(),errors=[]
    p.setDefaultTimeout(8500)
    p.on('pageerror',e=>errors.push(e.message))
    p.on('response',r=>{if(r.status()>=400)errors.push(new URL(r.url()).pathname)})
    await p.route('**/*',r=>r.request().method()==='GET'&&new URL(r.request().url()).origin===origin?r.continue():r.abort())
    await p.goto(origin+'/'+query)
    await p.locator(target).first().waitFor()
    await p.evaluate(async()=>{await document.fonts.ready;await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))})
    const {rules,over,batch,ready}=await p.evaluate(()=>({
      rules:Array.from(document.querySelector('head style').sheet.cssRules,r=>r.cssText).sort(),
      over:document.documentElement.scrollWidth-innerWidth,
      batch:document.querySelector('script[data-batch]').dataset.batch,
      ready:!document.querySelector('[data-sheet]'),
    }))
    assert.deepEqual(errors,[])
    assert(ready&&rules.length>3000&&over<=1,JSON.stringify({name,ready,over,n:rules.length}))
    const png=await p.screenshot({animations:'disabled'})
    if(port===newPort)await fs.writeFile(output+'/'+name+'-'+width+'.png',png)
    return {batch,rules:sha(JSON.stringify(rules)),n:rules.length,screen:sha(png)}
  }finally{await c.close()}
}
;(async()=>{
  const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{
    for(const row of routes.filter(r=>['okun','daily','journal','desk'].includes(r[0])&&(!only.length||only.includes(r[0])))){
      try{
        const a=await capture(b,row,oldPort),z=await capture(b,row,newPort)
        console.log(row[0],row[1],JSON.stringify(z),'screen match',a.screen===z.screen)
        assert.equal(a.batch,z.batch)
        assert.ok(a.n>3000 && z.n>3000)
        assert.equal(a.screen,z.screen)
      }catch(e){process.exitCode=1;console.error(row[0],String(e).slice(0,350))}
    }
  }finally{await b.close()}
})()
