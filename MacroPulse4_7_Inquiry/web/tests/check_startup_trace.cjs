const {chromium}=require('playwright-core')
;(async()=>{
 const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
 try{for(const port of process.argv.slice(2)){
   const ctx=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,locale:'zh-CN',serviceWorkers:'block'})
   await ctx.route('**/*',r=>new URL(r.request().url()).port===port?r.continue():r.abort())
   const p=await ctx.newPage(),cdp=await ctx.newCDPSession(p)
   await cdp.send('Network.enable')
   await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:80,downloadThroughput:1500000,uploadThroughput:500000})
   await cdp.send('Network.setCacheDisabled',{cacheDisabled:true})
   await p.addInitScript(()=>{
    const times=window.times={}
    const observe=new MutationObserver(()=>{
      for(const s of ['style[data-words]','style:not([data-sheet])','.app','.lead','.plot svg']){
        if(document.querySelector(s))times[s]??=performance.now()
      }
    })
    observe.observe(document,{childList:true,subtree:true,attributes:true})
    const f=window.fetch
    window.fetch=function(...args){times.prefetch=performance.now();return f(...args)}
    const decoder=TextDecoder.prototype.decode
    TextDecoder.prototype.decode=function(...args){times['decode '+args[0]?.length]=performance.now();return decoder.apply(this,args)}
   })
   await p.goto('http://127.0.0.1:'+port+'/?page=overview&country=USA&metric=gdp_real_growth')
   await p.locator('.lead .plot svg').first().waitFor()
   console.log(port,await p.evaluate(()=>[times,[...performance.getEntriesByType('navigation'),...performance.getEntriesByType('resource')].map(r=>[new URL(r.name).pathname,r.startTime,r.responseStart,r.responseEnd,r.transferSize])]))
   await ctx.close()
 }}finally{await browser.close()}
})()
