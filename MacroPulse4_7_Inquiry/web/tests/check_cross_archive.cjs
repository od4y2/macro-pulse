// Real browser, empty profiles and synthetic edits only. Persist transfer bytes
// in the private temporary directory between stages. Never log IDs or words.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os')
const {spawnSync}=require('node:child_process')
const {chromium}=require('playwright-core')
const [port,previous,run,folder,...stages]=process.argv.slice(2)
const base='http://127.0.0.1:'+port+'/',old='http://127.0.0.1:'+previous+'/'
const dir=path.join(os.tmpdir(),run),key='macropulse.personal.cross.v1'
const journal='?page=research&journal=1'
const link='?story=jobs&country=CHN&year=2023&match=gap&xv=1&target=DEU'
const text='  LOCAL-ONLY-INQUIRY  ',note='LOCAL-ONLY-CONDITION'
let stage='setup',unsafe=0,requests=0,mutations=0
function ok(x,msg){if(!x)throw Error(msg)}
ok([port,previous].every(k=>/^\d{4,5}$/.test(k))&&port!==previous&&/^mp-inquiry-[a-z0-9]+$/.test(run)&&
  fs.statSync(folder).isDirectory()&&stages.length,'arguments')
if(!fs.existsSync(dir))fs.mkdirSync(dir,{mode:0o700})
ok(fs.lstatSync(dir).isDirectory()&&!(fs.statSync(dir).mode&0o077),'temp')
const write=(k,v)=>fs.writeFileSync(path.join(dir,k),v,{mode:0o600})
const read=k=>fs.readFileSync(path.join(dir,k),'utf8')
const bytes=k=>JSON.stringify(JSON.parse(read(k)).parts.cross)
const raw=p=>p.evaluate(k=>localStorage.getItem(k),key)
const docs=async p=>JSON.parse(await raw(p))
const enc=JSON.stringify
const ids=new Set()
function secrets(file){
 for(const e of JSON.parse(file).parts.cross){
   ids.add(e.id);for(const v of e.versions)ids.add(v.id)
 }
}
function leaks(s){return s.includes('LOCAL-ONLY')||Array.from(ids).some(v=>s.includes(v))}
const button=(p,name)=>p.getByRole('button',{name,exact:true})
const pass=(...args)=>console.log('PASS',...args)
const snap=async(p,name)=>p.screenshot({path:path.join(folder,name+'.png'),maskColor:'#e4e4e4',mask:[p.locator('blockquote:visible,.savedFinding blockquote+p:visible,textarea:visible')]})
const check=async p=>{
 ok(!leaks(await p.evaluate(()=>[location.href,...Array.from(document.links,x=>x.href)].map(decodeURIComponent).join())), 'private address')
 ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'overflow')
}
let browser
async function context(host=base,en=false){
 const c=await browser.newContext({viewport:en?{width:320,height:680}:{width:390,height:844},isMobile:true,
   hasTouch:true,locale:en?'en-US':'zh-CN',colorScheme:en?'dark':'light',reducedMotion:'reduce',serviceWorkers:'block'})
 c.setDefaultTimeout(7000)
 c.setDefaultNavigationTimeout(20000)
 c.on('page',p=>{
   p.on('console',event=>{if(leaks(event.text())){console.error(stage,'private console');unsafe++}})
   p.on('pageerror',error=>{
     console.error(stage,'browser exception',error.name,leaks(error.message)?'private':error.message.slice(0,80),
       error.stack.match(/assets\/[a-zA-Z0-9_-]+\.js:[0-9]+:[0-9]+/g)?.slice(0,4))
     unsafe++
   })
 })
 if(en)await c.addInitScript(origin=>{
   // Playwright also injects before navigation into about:blank. Never seed
   // preferences on a document outside this isolated test origin.
   if(location.origin!==origin)return
   localStorage.setItem('macropulse.locale.v1','en');localStorage.setItem('macropulse.theme.v1','dark')
 },new URL(host).origin)
 await c.route('**/*',async r=>{
   const req=r.request(),u=new URL(req.url())
   if(u.origin+'/'!==host||req.method()!=='GET'||leaks(decodeURIComponent(req.url())+enc(req.headers()))){
     console.error(stage,'unsafe request',u.protocol,req.method(),leaks(decodeURIComponent(req.url())+enc(req.headers())))
     unsafe++
     return r.abort()
   }
   requests++
   return r.continue()
 })
 return c
}
async function download(p,scope,label){
 const event=p.waitForEvent('download')
 await button(scope,label).tap()
 return fs.readFileSync(await (await event).path(),'utf8')
}
const transfer=p=>p.locator('.localTransfer')
async function backup(p,name,en=false){
 const t=transfer(p)
 if(!await t.evaluate(el=>el.open))await t.locator('summary').tap()
 const box=t.locator('.jCheck').filter({hasText:/4[.]7/}).locator('input')
 await box.check()
 const file=await download(p,t,en?'Download transfer file':'导出迁移文件')
 const q=JSON.parse(file)
 ok(q.manifest.length===7&&Object.keys(q.parts).join()==='cross'&&enc(q.parts.cross)===await raw(p),'selected file')
 write(name,file);secrets(file)
}
async function preview(p,file){
 const t=transfer(p)
 if(!await t.evaluate(el=>el.open))await t.locator('summary').tap()
 await t.locator('[type=file]').setInputFiles({name:'archive.json',mimeType:'application/json',buffer:Buffer.from(file)})
 return t.locator('.transferPreview')
}
async function load(c,k,where=''){
 const p=await c.newPage()
 await p.addInitScript(([key,value])=>{
   if(!localStorage.getItem(key))localStorage.setItem(key,value)
 },[key,bytes(k)])
 await p.goto(base+where)
 return p
}
async function save(){
 const c=await context(),p=await c.newPage()
 stage='preview'
 await p.goto(base+link)
 const start=p.locator('.crossStudy .studySave'),dialog=p.locator('.jCompose')
 await start.tap()
 ok(!await raw(p),'initial write')
 const copy=await dialog.innerText()
 ok(['DEU','CHN','2023','3/10','10','c30d501ea409'].every(v=>copy.includes(v)),'incomplete preview')
 await dialog.locator('summary').tap()
 const proof=await dialog.innerText()
 for(const v of ['3.137%','3.071%','6.049%','6.02%','0.037','SL.UEM.TOTL.ZS','SL.UEM.1524.ZS','2026-09-10'])ok(proof.includes(v),'four inputs')
 await snap(p,'preview')
 await button(dialog,'取消').tap()
 await dialog.waitFor({state:'hidden'})
 ok(!await raw(p),'cancel write')
 stage='denied and retry'
 await start.tap()
 await dialog.locator('[name=view]').fill(text)
 await dialog.locator('[name=condition]').fill(note)
 await p.evaluate(k=>{
   const set=Storage.prototype.setItem
   Storage.prototype.setItem=function(name,v){
     if(name===k){Storage.prototype.setItem=set;throw new DOMException('Quota','QuotaExceededError')}
     return set.call(this,name,v)
   }
 },key)
 await button(dialog,'确认保存').tap()
 await dialog.locator('[role=alert]').waitFor()
 ok(!await raw(p)&&await dialog.locator('[name=view]').inputValue()===text,'lost draft')
 await p.emulateMedia({media:'print'})
 ok(!await dialog.isVisible(),'print draft')
 await p.emulateMedia({media:'screen'})
 await button(dialog,'确认保存').tap()
 await dialog.waitFor({state:'hidden'})
 const [first]=await docs(p)
 ids.add(first.id);ids.add(first.versions[0].id)
 const v=first.versions[0],d=v.evidence.data
 ok(v.view===text&&v.condition===note&&d.target==='DEU'&&d.version===1&&d.n===10&&d.rows.length===10&&
   d.rows.every(r=>r.cells.length===4)&&d.hits.join()==='CHN,DEU,GBR','archive content')
 await check(p)
 const csv=await download(p,p.locator('.crossStudy'),'下载全样本 CSV ↓')
 ok(csv.includes('SL.UEM.1524.ZS')&&!leaks(csv),'private marker in CSV')
 pass('preview, cancel, blocked writer retains draft, retry, exact words, 40 inputs, no private marker in public CSV or links')
 stage='undo restore'
 await button(p,'撤销保存').tap()
 await p.getByText('已撤回，可在我的判断恢复').waitFor()
 ok((await docs(p))[0].versions.at(-1).action==='withdraw','undo')
 await p.goto(base+journal)
 await button(p,'恢复对照').tap()
 await p.locator('.findingCheck').waitFor()
 ok((await docs(p))[0].versions.length===3&&enc((await docs(p))[0].versions[0])===enc(v),'recovery')
 await p.emulateMedia({media:'print'})
 ok(!await p.locator('.jJournal').isVisible(),'private print')
 await p.emulateMedia({media:'screen'})
 await backup(p,'one')
 pass('withdraw, restore, private print suppressed, original unchanged and one independent file')
 stage='optional'
 await p.goto(base+link.replace('match=gap','match=pair'))
 await start.tap()
 await button(dialog,'确认保存').tap()
 await dialog.waitFor({state:'hidden'})
 const all=await docs(p)
 ok(all.length===2&&!all[0].versions[0].view&&enc(all[1].versions[0])===enc(v),'optional view')
 await p.goto(base+journal)
 await backup(p,'two')
 pass('blank interpretation saved without replacement; second independent comparison')
 await c.close()
}
async function resume(){
 const c=await context(),p=await load(c,'one')
 const slot=p.locator('#resume-slot a')
 await slot.waitFor()
 await p.locator('.studySave').first().waitFor()
 ok(await slot.innerText()==='继续对照'&&await raw(p)===bytes('one')&&await p.evaluate(()=>scrollY===0),'wrong resume')
 await check(p)
 await snap(p,'resume')
 const at=await p.evaluate(()=>Math.round(performance.now()))
 await slot.tap()
 await p.locator('#crossTarget').waitFor()
 ok(new URL(p.url()).searchParams.get('year')==='2023'&&new URL(p.url()).searchParams.get('match')==='gap','resume conditions')
 await p.keyboard.press('Escape')
 await p.locator('#resume-slot a:focus').waitFor()
 ok(await raw(p)===bytes('one'),'read modified')
 pass('unchanged comparison visible on home, fixed target/year/mode restored; back focuses trigger; observed home ms',at)
 await p.evaluate(()=>{Object.defineProperty(navigator,'onLine',{value:false,configurable:true});dispatchEvent(new Event('offline'))})
 await slot.filter({hasText:'暂不能核对'}).waitFor()
 await p.evaluate(()=>{delete navigator.onLine;dispatchEvent(new Event('online'))})
 await slot.filter({hasText:'继续对照'}).waitFor()
 ok(await raw(p)===bytes('one'),'offline write')
 pass('offline unknown, online resumes, no hidden writes')
 await c.close()
}
async function synthetic(p,get){
 await p.route(base+'api/overview?*',async route=>{
   const res=await route.fetch(),json=await res.json()
   const y=iso=>json.economies.find(e=>e.iso===iso).cards.find(c=>c.indicator_id==='youth_unemployment_rate').points.find(v=>v.period==='2023-01-01')
   const mode=get()
   if(mode==='fail')return route.abort()
   if(mode==='unknown')y('DEU').vintage=null
   if(mode==='swap'){y('DEU').value=5.980;y('JPN').value=4.500}
   if(mode==='small')y('DEU').value=6.021
   if(mode==='lost')y('DEU').value=null
   if(mode==='flip')y('CHN').value=14
   mutations++
   return route.fulfill({response:res,json})
 })
}
async function review(){
 const c=await context(),p=await load(c,'two',journal)
 await synthetic(p,()=> 'swap')
 stage='swap'
 await p.goto(base)
 const slot=p.locator('#resume-slot a')
 await slot.filter({hasText:'待复查 2'}).waitFor()
 const at=await p.evaluate(()=>Math.round(performance.now()))
 await p.locator('.studySave').first().waitFor()
 await check(p)
 await snap(p,'two')
 ok(await raw(p)===bytes('two'),'read write')
 await slot.tap()
 await p.locator('.savedFinding:focus').waitFor()
 const card=p.locator('.savedFinding').filter({has:p.locator('blockquote')})
 const changes=card.locator('.findingCheck')
 await changes.getByText('待复查',{exact:true}).waitFor()
 const detail=await changes.innerText()
 for(const v of ['DEU 2023 青年 修订 6.02% → 5.98%','JPN 2023 青年 修订 4.116% → 4.5%','加入 · JPN','退出 · DEU',
   '3/10 · CHN, DEU, GBR → 升 · 3/10 · CHN, GBR, JPN'])ok(detail.includes(v),'missing revision')
 ok(await raw(p)===bytes('two')&&p.url()===base+journal,'automatic review')
 await changes.scrollIntoViewIfNeeded()
 await snap(p,'swap')
 await check(p)
 await button(changes,'修订判断').tap()
 await changes.locator('[name=view]').fill('LOCAL-ONLY-REVISE')
 await button(changes,'保存新版本').tap()
 await card.getByText('v4 · 修订',{exact:false}).waitFor()
 const newer=await docs(p),prior=JSON.parse(bytes('two'))
 ok(newer[1].versions.length===4&&enc(newer[1].versions.slice(0,3))===enc(prior[1].versions)&&enc(newer[0])===enc(prior[0]),'revision chain')
 await p.goBack()
 await p.locator('#resume-slot a:focus').filter({hasText:'待复查 1'}).waitFor()
 await slot.tap()
 const other=p.locator('.savedFinding:focus')
 await button(other,'暂缓').tap()
 await p.getByText('已暂缓，仍可复查',{exact:true}).waitFor()
 ok(enc((await docs(p))[1])===enc(newer[1]),'defer affects peer')
 await backup(p,'after')
 pass('two reminders, same 3/10 but DEU out and JPN in, read-only until revision; peer unchanged; defer; observed notification ms',at)
 await c.close()
}
async function retry(){
 const c=await context(),p=await c.newPage()
 let mode='unknown'
 await synthetic(p,()=>mode)
 await p.goto(base+journal)
 await p.evaluate(([k,v])=>localStorage.setItem(k,v),[key,bytes('one')])
 await p.goto(base)
 const slot=p.locator('#resume-slot a')
 await slot.filter({hasText:'暂不能核对'}).waitFor()
 await slot.tap()
 const h=p.locator('.findingCheck')
 await h.getByText('暂时无法核对',{exact:false}).waitFor()
 mode='fail'
 await button(h,'刷新复查').tap()
 await h.getByText('暂时无法核对',{exact:false}).waitFor()
 for(const [k,expected] of [['small','0.037 → 0.038'],['lost','不再可比 · DEU'],['flip','参照方向 升 → 降']]){
   mode=k;stage=k
   await button(h,'刷新复查').tap()
   await h.getByText(expected,{exact:false}).waitFor()
   ok(await raw(p)===bytes('one'),'retry write')
   pass('same fixed evidence rechecked with isolated variant',mode)
 }
 const tab=await c.newPage()
 await synthetic(tab,()=>mode)
 await tab.goto(base+journal)
 await button(h,'修订判断').tap()
 const field=h.locator('[name=view]')
 await field.fill('LOCAL-ONLY-DRAFT')
 await button(tab.locator('.findingCheck'),'保留原判').tap()
 await p.getByText('记录或批次已变化',{exact:false}).waitFor()
 ok(await field.inputValue()==='LOCAL-ONLY-DRAFT'&&await button(h,'保存新版本').isDisabled(),'stale editor')
 await button(h,'取消').tap()
 pass('incompatible and failed refresh do not claim unchanged; cross-tab conflict preserves draft and disables stale action')
 await c.close()
}
async function restore(){
 const file=read('after')
 const b=await context(old),prev=await b.newPage()
 await prev.goto(old+journal)
 await preview(prev,file)
 await transfer(prev).getByText('文件损坏',{exact:false}).waitFor()
 ok(await prev.evaluate(()=>!['findings','studies','cross','contrasts'].some(k=>localStorage.getItem('macropulse.personal.'+k+'.v1'))),'legacy imported')
 await b.close()
 pass('separate new type rejected by real 4.6, no downgrade')
 const c=await context(base,true),p=await c.newPage()
 await p.goto(base+journal)
 const plan=await preview(p,file)
 await plan.getByText('2 / 0 / 0 / 0',{exact:false}).waitFor()
 ok(!await raw(p),'early import')
 await button(plan,'Cancel').tap()
 ok(!await raw(p),'cancel import')
 await preview(p,file)
 await button(plan,'Restore new records only').tap()
 await transfer(p).getByText('Read back and verified',{exact:false}).waitFor()
 await p.reload()
 await p.locator('.findingHistory').nth(1).waitFor()
 ok(await raw(p)===bytes('after'),'read-back')
 await backup(p,'returned',true)
 ok(bytes('returned')===bytes('after'),'re-export')
 await p.goto(base)
 const slot=p.locator('#resume-slot a')
 await slot.waitFor()
 await p.locator('.studySave').first().waitFor()
 await check(p)
 await snap(p,'return-en')
 await slot.tap()
 await p.locator('.crossStudy h1').waitFor()
 await check(p)
 pass('empty 4.7 reimport, cancel, confirm, reload, real redownload, verified all histories, 320 dark English resume')
 await c.close()
}
async function webkit(){
 const r=spawnSync('/usr/bin/swift',[path.join(__dirname,'check_cross_webkit.swift'),port],
    {input:read('returned'),encoding:'utf8',timeout:120000})
 console.log(r.stdout)
 ok(r.status===0&&!r.error&&r.stdout.includes('PASS WebKit comparison archive'),'WebKit readback')
}
;(async()=>{
 if(stages.some(x=>x!=='webkit'))browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
 try{
   console.log('port',port,previous,browser?.version()??'WebKit')
   for(const task of stages){
     if(task!=='save')secrets(read('one'))
     stage=task
     await ({save,resume,review,retry,restore,webkit})[task]()
     ok(!unsafe,'private request, console or browser fault')
   }
   ok(!unsafe,'private request, console or browser fault')
   pass('public requests',requests,'isolated responses',mutations,'zero outbound, private IDs or markers')
 }finally{await browser?.close()}
})().catch(e=>{
 console.error('FAIL',stage,e.name,e.message.length<65&&!leaks(e.message)?e.message:'interaction interrupted',
   e.stack.split('\n').filter(t=>t.includes('check_cross_archive.cjs:')).map(t=>t.split('cjs:').pop()).join())
 process.exitCode=1
})
