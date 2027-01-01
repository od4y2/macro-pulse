// Isolated clients. Values below are independently read from the local frozen WDI supplement.
const assert=require('node:assert/strict')
const fs=require('node:fs')
const {chromium}=require('playwright-core')
const port=Number(process.argv[2]),out=process.argv[3],tasks=process.argv.slice(4)
assert(Number.isInteger(port)&&port>1024&&port<=65535&&tasks.length)
const origin='http://127.0.0.1:'+port
const entry=origin+'/?story=jobs&country=CHN&year=2023&jobEnd=2025&jobFollow=1'
const wdi=JSON.parse(fs.readFileSync('insights_wdi.json'))
const data=y=>['u','p','e'].map(k=>wdi.series[k].CHN[y])
const batch=JSON.parse(fs.readFileSync('../inputs.json')).batch_id
async function journey(b,task){
  const touch=task!=='lookup',en=!touch
  const view=task==='focus'?{width:320,height:680}:touch?{width:390,height:844}:{width:1440,height:900}
  const context=await b.newContext({locale:en?'en-US':'zh-CN',colorScheme:en?'light':'dark',serviceWorkers:'block',
    viewport:view,hasTouch:touch,isMobile:touch,reducedMotion:'reduce'})
  const p=await context.newPage(),errors=[],requests=[]
  const report={task,entry,view,batch,locale:en?'en-US':'zh-CN',color:en?'light':'dark',touch,browser:b.version(),requests,steps:[]}
  const traces=(step,obj={})=>report.steps.push({step,...obj})
  const el=s=>p.locator(s).first()
  const action=s=>touch?el(s).tap():el(s).press('Enter')
  const checkWidth=async()=>assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
  const confirmed=async()=>{await el('.storyAction[href*="laborYear=2023"]').waitFor();assert.equal(p.url(),entry)}
  const focused=async s=>p.waitForFunction(q=>document.activeElement.matches(q),s)
  const capture=async tag=>p.screenshot({path:out+'/'+task+'-'+tag+'.png',fullPage:true,timeout:30000})
  const input='dialog.search input'
  if(en)await context.addInitScript(()=>localStorage.setItem('macropulse.locale.v1','en'))
  p.on('pageerror',e=>errors.push(e.message))
  p.setDefaultTimeout(5500)
  let faults=task==='faults'?['503','source']:task==='unavailable'?['unavailable']:[]
  await context.route('**/*',async r=>{
    const req=r.request(),u=new URL(req.url())
    if(u.origin!==origin||req.method()!=='GET'||/LFPR|SL\.TLF|SL\.EMP|劳动参与|population|participation/i.test(decodeURIComponent(u.search))){
      errors.push('unexpected request '+u.pathname);return r.abort()
    }
    if(u.pathname==='/api/labor'){
      const fault=u.searchParams.has('share')?faults.shift():undefined
      requests.push({path:u.search,fault})
      if(fault==='503')return r.fulfill({status:503,json:{}})
      if(fault==='unavailable'){
        const response=await r.fetch(),json=await response.json()
        json.rows[1]={year:2024,u:json.rows[1].u,issue:'unavailable'}
        return r.fulfill({response,json})
      }
      if(fault==='source'){
        const response=await r.fetch(),json=await response.json()
        json.codes.u='other'
        return r.fulfill({response,json})
      }
    }
    return r.continue()
  })
  async function inspect(y){
    const pair=el('.shareFocus')
    await pair.waitFor()
    const text=await pair.innerText()
    const rows=await p.locator('.shareTable tbody tr').evaluateAll(rows=>rows.map(r=>[...r.cells].map(c=>c.textContent)))
    assert.equal(rows.length,2)
    const math=await p.locator('.shareMath span').allTextContents()
    const computed=[]
    for(let i=0;i<2;i++){
      const yr=y-1+i,raw=data(yr)
      assert.deepEqual(rows[i].slice(0,4),[String(yr),...raw.map(v=>v+'%')])
      const [u,part,e]=raw
      const implied=Math.round((100-u)*part*1e6)/1e8
      const residual=Math.round((e-implied)*1e8)/1e8
      assert(math[i].includes('= '+implied+'%')&&math[i].includes('= '+residual+' 个百分点'),math[i])
      computed.push({yr,implied,residual})
    }
    assert.equal(await p.locator('.shareTable [data-exception]').count(),Number(y===2024))
    assert.match(text,y===2024?/参与率下降/:/就业人口占比上升/)
    const body=await el('.laborShares').innerText()
    for(const token of ['15 岁及以上','仅凭比率无法判断就业人数',wdi.updated,wdi.collected,batch.slice(0,12),...Object.keys(wdi.sha256)])assert(body.includes(token),token)
    await checkWidth()
    traces('year '+y,{text,computed,rows,math})
    await capture(y)
  }
  try{
    await p.goto(entry)
    await confirmed()
    if(task==='pairs'){
      const board=el('.macroBoard select')
      await board.selectOption('cpi_inflation')
      const choices=await p.locator('.macroBoard select').evaluateAll(a=>a.map(x=>x.value))
      for(const y of [2023,2024]){
        const selector=y===2023?'.jointLink':'.alsoCheck'
        const link='.jobsContext '+selector+':visible'
        await el(link).evaluate(x=>x.scrollIntoView({block:'center',behavior:'instant'}))
        const before=await p.evaluate(()=>scrollY)
        assert((await el(link).innerText()).includes(y-1+'–'+y))
        await action(link)
        await inspect(y)
        await action('.returnToJobs')
        await confirmed()
        await focused(selector)
        assert.deepEqual(await p.locator('.macroBoard select').evaluateAll(a=>a.map(x=>x.value)),choices)
        const after=await p.evaluate(()=>scrollY)
        assert(Math.abs(after-before)<5,JSON.stringify({before,after}))
        traces('return',{before,after,selector,choices})
      }
    }else if(task==='focus'){
      await action('.jobsContext .alsoCheck:visible')
      await el('.shareFocus').waitFor()
      await focused('.returnToJobs')
      const rects=await p.locator('.returnToJobs,.shareFocus span').evaluateAll(nodes=>nodes.map(node=>{
        const {top,bottom,left,right}=node.getBoundingClientRect()
        return {top,bottom,visible:node.contains(document.elementFromPoint((left+right)/2,(top+bottom)/2))}
      }))
      traces('visible on arrival',{rects})
      await p.screenshot({path:out+'/focus.png'})
      assert.equal(rects.length,4)
      assert(rects.every(r=>r.visible&&r.top>0&&r.bottom<=view.height))
      await checkWidth()
      await p.keyboard.press('Enter')
      await confirmed()
      await focused('.alsoCheck')
      traces('keyboard return')
    }else if(task==='unavailable'){
      await action('.jobsContext .alsoCheck:visible')
      const row=await el('#share-2024').innerText()
      assert.match(row,/4.59%.*—.*—.*unavailable/)
      assert.equal(await p.locator('.shareFocus,.laborShares .studySave,.shareMath').count(),0)
      await capture('source-offline')
      await action('.laborShares button.secondary')
      await el('.shareFocus').waitFor()
      await el('.laborShares .studySave').waitFor()
      traces('supplement absent then restored',{row})
      await action('.returnToJobs')
      await confirmed()
      await focused('.alsoCheck')
    }else if(task==='faults'){
      await action('.jobsContext .alsoCheck:visible')
      for(const issue of ['503','source']){
        await el('.laborShares [role=alert]').waitFor()
        assert.equal(await p.locator('.shareFocus,.shareTable,.shareMath').count(),0)
        const body=await el('.laborShares').innerText()
        assert.match(body,/主库总体失业率.*4.67%.*4.59%/)
        await checkWidth()
        await capture(issue)
        traces(issue,{body})
        const n=requests.length
        await action('.laborShares button.secondary')
        await el('.shareFocus,.laborShares [role=alert]').waitFor()
        assert.equal(requests.length,n+1)
      }
      await inspect(2024)
      await action('.returnToJobs')
      await confirmed()
      await focused('.alsoCheck')
      traces('retry and return')
    }else if(task==='lookup'){
      const variants=[['中国 2024 年劳动参与率','p'],['LFPR','p'],['SL.TLF.CACT.ZS','p'],['SL.EMP.TOTL.SP.ZS','e'],
        ['Labour force participation rate','p'],['Employment-to-population ratio','e']]
      await p.keyboard.press('Control+k')
      const lookup='.cmdPlan a[href*="plan=shares"]'
      for(const [label,k] of variants){
        await el(input).fill(label)
        await el(lookup+'[href*="share='+k+'"]').waitFor()
        const href=await el(lookup).getAttribute('href')
        const q=new URLSearchParams(href)
        assert.equal(q.get('country'),'CHN')
        assert.equal(q.get('share'),k)
        assert(!decodeURIComponent(href).includes(label))
        traces('lookup '+label,{href})
        if(label.includes('2024')||k==='e'&&label.startsWith('Employment')){
          if(label.includes('2024'))assert.deepEqual([q.get('from'),q.get('through')],['2024','2024'])
          await el(input).press('Enter')
          await focused(lookup)
          await p.keyboard.press('Enter')
          await el('.shareTable').waitFor()
          const title=await el('.laborShares h2').innerText()
          if(label.includes('2024'))assert.match(title,/64.91%/)
          assert(title.includes(k==='e'?'Employment-to-population ratio':'Labour force participation rate'))
          await checkWidth()
          await capture(k)
          await action('.returnToJobs')
          await confirmed()
          await focused('.search')
          traces('back to search',{title})
          if(k==='p')await p.keyboard.press('Control+k')
        }
      }
    }else throw Error('unknown case')
    assert.deepEqual(errors,[])
    report.pass=true
    console.log('PASS',task,report.steps.length,requests.length)
  }catch(e){
    report.failure=String(e)
    report.errors=errors
    await capture('fail')
    console.log('FAIL',task,e.message)
    process.exitCode=1
  }finally{
    fs.writeFileSync(out+'/'+task+'.json',JSON.stringify(report,null,2))
    await context.close()
  }
}
;(async()=>{
  fs.mkdirSync(out,{recursive:true})
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try{for(const task of tasks)await journey(browser,task)}finally{await browser.close()}
})()
