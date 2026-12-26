// Local read-only journeys. Each path starts without stored country, group or draft.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<65536,'Provide a local preview port and, optionally, a case filter')
const origin='http://127.0.0.1:'+port
const viewports=[[320,640],[390,844],[1024,768],[1440,900]]

async function withPage(browser,viewport,builds,check){
  const context=await browser.newContext({
    viewport,locale:'zh-CN',serviceWorkers:'block',isMobile:viewport.width<=390,hasTouch:viewport.width<=390,
  })
  const errors=[], requests=[]
  try{
    await context.route('**/*',route=>{
      const request=route.request(), url=new URL(request.url())
      if(url.origin!==origin||request.method()!=='GET'){
        errors.push('Unexpected request '+url.pathname)
        return route.abort()
      }
      if(/^\/assets\/index-[\w-]+\.js$/.test(url.pathname))builds.add(url.pathname)
      if(url.pathname.startsWith('/api/'))requests.push(url)
      return route.continue()
    })
    // Observe the exact clipboard payload, without granting system clipboard access.
    await context.addInitScript(()=>Object.defineProperty(navigator,'clipboard',{
      value:{writeText:async text=>{window.copiedLink=text}},
    }))
    const page=await context.newPage()
    page.setDefaultTimeout(6500)
    page.on('pageerror',e=>errors.push(e.message))
    await check(page,requests)
    assert.deepEqual(errors,[])
  }finally{await context.close()}
}

async function shell(page,destination){
  const mobile=page.viewportSize().width<1101
  if(mobile)await page.locator('header .mobile.icon').click()
  const attr=['comparison','country','provenance','briefing'].includes(destination)?'data-shortcut':'data-view'
  await page.locator((mobile?'dialog.nav':'aside')+' ['+attr+'='+destination+']').click()
}

async function copied(page){
  await page.evaluate(()=>{window.copiedLink=null})
  await page.getByRole('button',{name:/^复制(本地链接|本机链接，仅在这台电脑打开|研究条件)$/}).click()
  const link=await page.evaluate(()=>window.copiedLink)
  assert.equal(new URL(link).origin,origin)
  return link
}

async function run(cases,check){
  const filter=new RegExp(process.argv[3]??'')
  const jobs=cases.flatMap(test=>viewports.flatMap(([width,height])=>test.paths.map(path=>({
    test,path,key:[test.id,width,path].join('/'),viewport:{width,height},
  })))).filter(job=>filter.test(job.key))
  const count=jobs.length
  assert.ok(count,'No matching continuity cases')
  assert.equal(new Set(jobs.map(j=>j.key)).size,count)
  if(!process.argv[3])assert.equal(count,72)
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  const builds=new Set()
  let failed=0
  async function worker(){
    while(jobs.length){
      const {key,test,path,viewport}=jobs.shift()
      const fresh=fn=>withPage(browser,viewport,builds,fn)
      try{
        await fresh((page,requests)=>check({test,path,page,requests,fresh}))
        console.log('PASS',key)
      }catch(error){
        failed++
        console.error('FAIL',key,error.message.replace(/\s+/g,' ').slice(0,600))
        if(failed===1)console.error(error.stack)
      }
    }
  }
  // Keep a small bound on parallel work and use a separate context per case.
  try{await Promise.all([worker(),worker()])}finally{await browser.close()}
  console.log('Preview',origin,...builds)
  console.log(count-failed,'passed,',failed,'failed')
  assert.equal(failed,0)
  assert.equal(builds.size,1,'Run against a single built preview')
}

module.exports={origin,run,shell,copied}
