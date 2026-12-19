"use strict";
// Local-only, no-capture companion to smoke_browser.js. Never click Generate.
const {chromium} = require("playwright-core");
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const {pathToFileURL} = require("node:url");
const cp = require("node:child_process");
const env=process.env;
const base=new URL(env.DASH_URL);
assert.equal(base.hostname,"127.0.0.1");
assert.equal(base.protocol,"http:");
const optionalFont=fs.readFileSync("src/macropulse/views/chrome_css.py","utf8").match(/@import url\('([^']+)'\)/)[1];
assert.equal(new URL(optionalFont).hostname, "fonts.googleapis.com");
const out=env.EVID_DIR;
assert(out && path.isAbsolute(out));
const key=(p,k)=>p.locator(".st-key-"+k).first();
async function download(page, button, file) {
  const ready=page.waitForEvent("download");
  await button.click();
  const dl=await ready;
  await dl.saveAs(file);
  assert.equal(await dl.failure(),null);
}
async function tab(page,name){
  await page.getByRole("tab",{name,exact:true}).first().click();
}
async function offline(browser, file, data, width){
  const offline=await browser.newContext({offline:true, javaScriptEnabled:false,viewport:{width,height:844}});
  const p=await offline.newPage();
  const requests=[];
  p.on("request",r=>requests.push(r.url()));
  await p.goto(pathToFileURL(file).href);
  assert.equal(await p.locator("h1").textContent(),data.title);
  const body=await p.locator("body").innerText();
  assert(body.includes(data.sample_id)&&body.includes(data.unit_y));
  assert(data.sources.length && data.sources.every(label=>body.includes(label)));
  assert.equal(await p.locator("tbody tr").count(),data.rows.length);
  assert.equal(await p.locator("circle").count(),data.rows.filter(r=>r.y!==null).length);
  assert.equal(await p.locator("script,img").count(),0);
  assert.equal(requests.length,1);
  const layout=await p.evaluate(()=>({
    overflow:document.documentElement.scrollWidth>innerWidth+1,
    clipped:[...document.querySelectorAll("svg text")].some(t=>{
      const r=t.getBoundingClientRect(), b=t.closest("svg").getBoundingClientRect();
      return r.left<b.left-1 || r.right>b.right+1;
    })
  }));
  assert.deepEqual(layout,{overflow:false,clipped:false});
  if(width===1440 && data.kind==="index"){
    const pdf=await p.pdf({format:"A4",preferCSSPageSize:true});
    const txt=cp.execFileSync("pdftotext",["-layout","-","-"],{input:pdf}).toString();
    const pages=txt.split("\f").filter(p=>p.trim());
    assert(pages.length>=2 && pages.every(p=>p.trim().length>80));
    assert(txt.includes("Reproducibility")&&txt.includes("Sources")&&txt.includes("100"));
    console.log("A4 pages", pages.map(p=>p.length));
  }
  await offline.close();
}
async function reports(browser,page,width){
  await tab(page,"Overview");
  for(const id of ["phillips_curve","us_china_gdp","rates_inflation","policymakers_knew"]){
    const ns="research-case-"+id;
    await key(page,"research-case-open-"+id).locator("button").click();
    const area=key(page,ns+"-export");
    const preview=key(page,ns+"-preview").locator("button");
    await preview.focus();
    await preview.press("Enter");
    await area.locator("iframe").waitFor();
    const file=path.join(out,width+"-"+id);
    for(const ext of ["json","html"]) await download(page,key(page,ns+"-"+ext).locator("button"),file+"."+ext);
    const data=JSON.parse(fs.readFileSync(file+".json","utf8"));
    assert.equal(data.case_id,id);
    assert((await area.innerText()).includes(data.report_id.slice(0,12)));
    await area.frameLocator("iframe").getByRole("heading",{name:data.title,exact:true}).first().waitFor();
    assert(fs.readFileSync(file+".html","utf8").includes(data.report_id));
    await offline(browser,file+".html",data,width);
    console.log(width,id,data.rows.length,data.sample_id.slice(0,12));
    if(id==="phillips_curve"){
      const lag=key(page,ns+"-lag").locator("input").first();
      await lag.fill("1"); await lag.press("Enter");
      await page.waitForFunction(({s,last})=>{
        const box=document.querySelector(".st-key-"+s+"-export");
        return box?.textContent.includes("Report ")&&!box.textContent.includes(last)&&!box.querySelector("iframe");
      },{s:ns,last:data.report_id.slice(0,12)});
      await key(page,ns+"-reset").locator("button").click();
      await area.getByText(data.report_id.slice(0,12),{exact:false}).first().waitFor();
    }
    await key(page,ns+"-close").locator("button").click();
    await area.waitFor({state:"detached"});
  }
}
async function inference(page,width){
  await tab(page,"Research lab");
  const result=key(page,"inference-result");
  const wait=async (text)=>result.getByText(text,{exact:false}).first().waitFor();
  async function save(label){
    const file=path.join(out,width+"-"+label+".json");
    await download(page,key(page,"inference-export").locator("button"),file);
    return JSON.parse(fs.readFileSync(file,"utf8"));
  }
  await wait("Classical OLS");
  const classical=await save("classical");
  assert.equal(classical.covariance,"classical");
  await key(page,"inference-covariance").getByText("HAC",{exact:true}).click();
  await wait("Newey");
  const hac=await save("hac");
  assert.equal(hac.covariance,"hac");
  const left=classical.samples[0],right=hac.samples[0];
  assert.equal(left.sample_id,right.sample_id);
  assert.equal(left.inference.slope,right.inference.slope);
  assert.notEqual(left.inference.slope_se,right.inference.slope_se);
  await result.getByText("Residuals over time",{exact:true}).click();
  const residuals=result.frameLocator("iframe").locator("svg[aria-label^='OLS residuals']");
  await residuals.waitFor();
  assert.equal(await residuals.locator("line").count(),right.rows.length+1);
  await key(page,"inference-compare").getByText("Compare a second lag").click();
  await wait("Lag 1 · n=");
  const pair=await save("common");
  assert.equal(pair.samples.length,2);
  assert(pair.common_dates);
  assert.deepEqual(pair.samples[0].matched_y_periods,pair.samples[1].matched_y_periods);
  const other=key(page,"inference-other").locator("input").first();
  await other.fill("2");await other.press("Enter");
  await wait("Lag 2 · n=");
  const changed=await save("lag2");
  assert.equal(changed.samples[1].parameters.lag_steps,2);
  await key(page,"inference-common").getByText("Use common outcome dates").click();
  await page.getByText("Each lag uses every available pair.",{exact:false}).first().waitFor();
  const separate=await save("separate");
  assert(!separate.common_dates);
  assert.equal(separate.samples[0].sample_id,left.sample_id);
  console.log(width,"OLS / HAC",left.inference.n,left.inference.slope,left.inference.slope_se,right.inference.slope_se,"intersection",pair.samples[0].rows.length,changed.samples[0].rows.length);
}

async function stability(page,width){
  await tab(page,"Research lab");
  await key(page,"stability-enable").getByText("Explore the 2008 split and rolling slopes").click();
  const panel=key(page,"stability-panel");
  async function save(label){
    const file=path.join(out,width+"-"+label+".json");
    await download(page,key(page,"stability-export").locator("button"),file);
    return JSON.parse(fs.readFileSync(file,"utf8"));
  }
  await panel.getByText("Slope change alone",{exact:false}).first().waitFor();
  await panel.locator(".js-plotly-plot").first().waitFor();
  const primary=await save("split");
  assert.equal(primary.specification.split.status,"ok");
  assert.equal(primary.specification.exploratory,false);
  assert.equal(primary.specification.sample_id,primary.sample.sample_id);
  const valid=primary.windows.filter(r=>r.status==="ok");
  assert(valid.length>1);
  assert(valid.every(r=>r.n===10 && r.end===r.start+9 && r.first_period.startsWith(String(r.start)) && r.last_period.startsWith(String(r.end))));
  const target=valid.at(-2);
  const box=panel.getByRole("combobox").first();
  const option=page.locator('[role="option"]').filter({hasText:String(target.end)}).first();
  for(let attempt=0;attempt<3;attempt++){
    await box.click();
    if(await option.waitFor({timeout:2500}).then(()=>true,()=>false))break;
  }
  await option.click({timeout:3000});
  await panel.getByText(target.start+"–"+target.end+" · n=10",{exact:false}).first().waitFor();
  await key(page,"stability-period").getByText("2020–2024 only").click();
  await panel.getByText("Descriptive only",{exact:false}).first().waitFor();
  await panel.locator(".js-plotly-plot").first().waitFor({state:"detached"});
  const short=await save("short");
  assert.equal(short.sample.rows.length,5);
  assert(!("inference" in short.sample || "fit" in short.sample));
  assert.equal(short.specification.split.chow_p,null);
  assert(short.windows.every(r=>r.slope===null && r.ci_low===null));
  assert.equal(await panel.getByText("Slope change alone",{exact:false}).count(),0);
  console.log(width,"windows",valid.length,"selected",target.end,"descriptive",short.sample.rows.length);
}

async function template(page,width){
  await tab(page,"AI briefing");
  const visible=page.getByText("Trace a finding",{exact:true}).first();
  await key(page,"briefing-template").locator("button").click();
  await visible.waitFor();
  const file=path.join(out,width+"-briefing.json");
  await download(page,key(page,"briefing-evidence-download").locator("button"),file);
  const audit=JSON.parse(fs.readFileSync(file,"utf8"));
  assert.equal(audit.country,"USA");
  assert.equal(audit.status,"preview");
  assert.equal(audit.run_id,null);
  const ids=new Set(audit.observations.map(o=>o.observation_id));
  assert(audit.claims.length>0 && audit.claims.every(c=>c.observation_ids.every(id=>ids.has(id))));
  await choose(page,"briefing-country","BRA");
  await visible.waitFor({state:"detached"});
  assert.equal(await key(page,"briefing-evidence-download").count(),0);
  await tab(page,"Overview");
  assert.equal(await page.getByText("Briefing preview",{exact:true}).count(),0);
  console.log(width,"verified local template",audit.claims.length,"claims",ids.size,"rows, no POST, changed economy cleared");
}

async function choose(page,id,label){
  const box=key(page,id).getByRole("combobox").first();
  if((await box.inputValue()).includes(label))return;
  const options=page.locator('[role="option"]');
  for(let i=0;i<3;i++){
    await box.click();
    if(await options.first().waitFor({timeout:2000}).then(()=>true,()=>false))break;
  }
  const target=options.filter({hasText:label}).first();
  if(!await target.isVisible())await box.fill(label);
  await target.click({timeout:6000});
  await page.waitForFunction(({id,label})=>document.querySelector(".st-key-"+id+' [role="combobox"]')?.value.includes(label),{id,label});
}
async function journey(browser,page,width){
  await tab(page,"Overview");
  const visible=page.locator('[data-testid="stMetricValue"]:visible');
  await visible.filter({hasText:"2.16 % per year"}).first().waitFor();
  const idle=async()=>page.waitForFunction(()=>!document.querySelector('[data-testid="stStatusWidget"],[data-testid="stSpinner"]'));
  await idle();
  assert.equal(await page.getByText(/ZZTEST|SYNTHETIC TEST DATA|coming soon|placeholder/i).count(),0);
  await tab(page,"Country view");
  await choose(page,"country-view-economy","CHN");
  await page.getByRole("heading",{name:/^CHN /}).first().waitFor();
  await idle();
  await tab(page,"Comparison view");
  await choose(page,"comparison-indicator","Real GDP growth");
  await key(page,"comparison-view-chart").locator(".js-plotly-plot").first().waitFor();
  await idle();
  await choose(page,"comparison-indicator","Real GDP level (constant LCU)");
  await page.getByText("GDP-level coverage",{exact:false}).first().waitFor();
  await idle();
  await page.locator(".st-key-comparison-preset-us-chn button:visible").filter({hasText:"US–China"}).first().click();
  await page.waitForFunction(()=>{
    const tags=document.querySelectorAll(".st-key-comparison-countries [data-tag]");
    return Array.from(tags,t=>(t.getAttribute("aria-label")||t.textContent).trim().slice(0,3)).sort().join() === "CHN,USA";
  });
  await idle();
  await key(page,"comparison-value-mode").getByText("Indexed (base = 100)",{exact:true}).click();
  const indexed=key(page,"comparison-indexed-export").locator("button").first();
  await indexed.waitFor();
  await idle();
  await download(page,indexed,path.join(out,width+"-indexed.csv"));
  console.log(width,"country CHN, annual GDP comparison, US–China indexed");
  await tab(page,"Research lab");
  for(const [preset,indicator] of [["okun","growth"],["phillips","Unemployment"]]){
    await page.locator(".st-key-research-lab-preset-"+preset+" button:visible").first().click();
    await page.waitForFunction(label=>document.querySelector('.st-key-research-lab-x [role="combobox"]')?.value.includes(label),indicator);
    await idle();
  }
  await inference(page,width);
  await stability(page,width);
  await tab(page,"Provenance view");
  await choose(page,"provenance-country","USA");
  await idle();
  await choose(page,"provenance-indicator","Real GDP level (US)");
  await key(page,"provenance-threepoint-period").first().waitFor();
  await idle();
  await key(page,"replay-mode").getByText("Historical cutoff",{exact:true}).click();
  await key(page,"replay-cutoff").first().waitFor();
  await idle();
  await download(page,key(page,"provenance-replay-export").locator("button").first(),path.join(out,width+"-replay.csv"));
  await template(page,width);
  await reports(browser,page,width);
  await idle();
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2),false);
  console.log(width,"journey finished, no page overflow");
}

async function main(){
  const browser=await chromium.launch({headless:true,executablePath:env.CHROME,args:["--disable-background-networking"]});
  try{
    for(const width of [1440,390]){
      const ctx=await browser.newContext({viewport:{width,height:width===390?844:900},acceptDownloads:true});
      const page=await ctx.newPage();
      page.setDefaultTimeout(35000);
      const failures=[];
      page.on("pageerror",()=>failures.push("exception"));
      page.on("requestfailed",r=>{if(!r.failure()?.errorText.includes("ABORTED"))failures.push("request")});
      await ctx.route("**/*",async route=>{
        const req=route.request();
        // Keep the dashboard's optional title font offline. The four HTML
        // exports independently require exactly one local document request.
        if(req.method()==="GET" && req.resourceType()==="stylesheet" &&
          req.url()===optionalFont)
          return route.fulfill({contentType:"text/css",body:""});
        if(new URL(req.url()).hostname!=="127.0.0.1" || req.method()==="POST" && /briefing|generate/.test(req.url())){
          failures.push("blocked");return route.abort();
        }
        await route.continue();
      });
      await page.goto(base.href);
      if(env.MODE==="inference") await inference(page,width);
      else if(env.MODE==="stability") await stability(page,width);
      else if(env.MODE==="template") await template(page,width);
      else if(env.MODE==="journey") await journey(browser,page,width);
      else await reports(browser,page,width);
      assert.equal(await page.locator('[data-testid="stException"]').count(),0);
      assert.deepEqual(failures,[]);
      await ctx.close();
    }
  }finally{await browser.close()}
}
main().catch(e=>{console.error(String(e.stack).slice(0,1150));process.exitCode=1});
