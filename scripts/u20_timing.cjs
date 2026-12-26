"use strict";
// Fresh browser on fresh loopback services. Measure click to changed result,
// not merely a different input value. Run once per cold process pair.
const fs=require("node:fs");
const assert=require("node:assert/strict");
const {chromium}=require("playwright-core");
const {DASH_URL,UVICORN_LOG,CHROME,SWITCHES}=process.env;
const host=new URL(DASH_URL);
assert.equal(host.hostname,"127.0.0.1");
assert.equal(host.protocol,"http:");
const access=()=>fs.readFileSync(UVICORN_LOG,"utf8").split("\n").filter(s=>s.includes(" HTTP/"));
const visibleSummary='[data-testid="stMarkdownContainer"]';
const warm=Number(SWITCHES||0);
const now=()=>Math.round(performance.now());
async function main(){
  const browser=await chromium.launch({headless:true,executablePath:CHROME,args:["--disable-background-networking"]});
  try{
    const ctx=await browser.newContext({viewport:{width:1440,height:900},serviceWorkers:"block"});
    let reqs=0,ws=0,blocked=0;
    const errors=[];
    const page=await ctx.newPage();
    page.setDefaultTimeout(24000);
    page.on("request",()=>reqs++);
    page.on("websocket",()=>ws++);
    page.on("requestfailed",r=>{if(!r.failure().errorText.includes("ABORTED")) errors.push("request")});
    page.on("pageerror",()=>errors.push("page"));
    page.on("console",m=>{if(m.type()==="error")errors.push("console")});
    await ctx.route("**/*",route=>{
      const req=route.request(),url=new URL(req.url());
      if(url.hostname==="fonts.googleapis.com" && req.resourceType()==="stylesheet"){
        blocked++; return route.fulfill({contentType:"text/css",body:""});
      }
      if(url.origin!==host.origin || req.method()==="POST"){
        errors.push("foreign or POST");return route.abort();
      }
      return route.continue();
    });
    const runs=[];
    const idle=()=>page.waitForFunction(()=>!document.querySelector('[data-testid="stStatusWidget"],[data-testid="stSpinner"]'),null,{polling:100});
    const mark=()=>[access().length,reqs,ws,now()];
    async function record(action,[lines,http,sockets,started]){
      const ms=now()-started;
      const calls=access().slice(lines);
      assert(calls.every(s=>s.includes('"GET ')&&s.includes('" 200 ')));
      assert.equal(await page.locator('[data-testid="stException"]').count(),0);
      runs.push({action,ms,api:calls.length,http:reqs-http,ws:ws-sockets});
    }
    const start=mark();
    await page.goto(DASH_URL,{waitUntil:"domcontentloaded"});
    const country=page.getByRole("tab",{name:"Country view",exact:true});
    await country.waitFor();
    await page.locator('[data-testid="stMetricValue"]:visible').filter({hasText:"2.16 % per year"}).first().waitFor();
    await idle();
    await record("Overview",start);
    if(warm){
      await country.click();
      const box=page.locator('.st-key-country-view-economy [role="combobox"]').first();
      const summary=page.locator(visibleSummary+":visible").filter({hasText:/vintage/}).first();
      await summary.waitFor();
      await idle();
      for(let i=0;i<warm;i++){
        const from=(await box.inputValue()).trim().slice(0,3);
        const to=from==="BRA"?"CHN":"BRA";
        const prev=await summary.textContent();
        const opt=page.locator('[role="option"]').filter({hasText:to}).first();
        for(let n=0;n<3;n++){
          await box.click();
          if(await opt.waitFor({timeout:2200}).then(()=>true,()=>false))break;
        }
        assert(await opt.isVisible());
        const before=mark();
        await opt.click();
        await page.waitForFunction(({prev,selector})=>{
          const first=Array.from(document.querySelectorAll(selector)).find(e=>e.offsetParent!==null && /vintage/.test(e.textContent));
          return first && first.textContent!==prev;
        },{prev,selector:visibleSummary},{polling:100});
        await page.getByRole("heading",{name:new RegExp("^"+to+" ")}).first().waitFor();
        await idle();
        assert((await box.inputValue()).trim().startsWith(to));
        await record(from+" to "+to,before);
      }
    }
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify({browser:browser.version(),runs,blocked,errors}));
    await ctx.close();
  }finally{await browser.close()}
}
main().catch(e=>{console.error(String(e.stack).slice(0,650));process.exitCode=1});
