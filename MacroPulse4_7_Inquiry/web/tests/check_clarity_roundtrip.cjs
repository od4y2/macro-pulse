// Controlled synthetic test only. Never attach to a user's profile. The resume
// directory is mode 0700 in TMPDIR, never an evidence directory. Never log IDs,
// words, storage keys/bytes, the download or error strings containing them.
const {chromium}=require('playwright-core'),fs=require('node:fs'),os=require('node:os'),path=require('node:path')
const {spawnSync}=require('node:child_process')
const [port,previous,staging,...steps]=process.argv.slice(2)
const dir=path.resolve(os.tmpdir(),staging)
if(![previous,port].every(k=>/^\d{4,5}$/.test(k))||previous===port||!/^mp-clarity-[a-z0-9]+$/.test(staging)||
  !steps.length||steps.some(x=>!['create','transfer','faults','rollback','webkit','updates'].includes(x)))throw Error('arguments')
if(!fs.existsSync(dir))fs.mkdirSync(dir,{mode:0o700})
if((fs.lstatSync(dir).mode&0o077)||!fs.lstatSync(dir).isDirectory())throw Error('temp access')
const read=f=>JSON.parse(fs.readFileSync(path.join(dir,f)))
const write=(f,v)=>fs.writeFileSync(path.join(dir,f),JSON.stringify(v),{mode:0o600})
const base='http://127.0.0.1:'+port+'/',old='http://127.0.0.1:'+previous+'/',journal='?page=research&journal=1'
const labels=['jobs','shares','index','difference','level','first lag','second lag','mean','omit','five']
const groups=['findings','contrasts','studies'],keys=groups.map(k=>'macropulse.personal.'+k+'.v1')
const original='中国和日本过去十年平均通胀率谁高？',marker='LOCAL-ONLY-'
const view=i=>marker+i+(i===0?' 我认为青年就业的变化可能比总体失业率更能反映入门岗位压力':' 本人判断')
const condition=i=>marker+'condition'+i
const enc=JSON.stringify, same=(a,b)=>enc(a)===enc(b)
const ok=(v,msg)=>{if(!v)throw Error(msg)}
const approx=(v,w)=>ok(Math.abs(v-w)<1e-7,'calculation')
let stage='setup',unsafe=0,requests=0,ids=[]
const log=(...args)=>{stage=args.join(' ');console.log(stage)}
const button=(p,name)=>p.getByRole('button',{name,exact:true}).first()
const text=p=>p.locator('body').innerText()
const raw=p=>p.evaluate(keys=>keys.map(k=>localStorage.getItem(k)),keys)
const docs=bytes=>bytes.flatMap(v=>JSON.parse(v||'[]'))
const inject=async(p,state)=>p.evaluate(([keys,values])=>keys.forEach((k,i)=>{if(values[i])localStorage.setItem(k,values[i])}),[keys,state])
const leaks=url=>{
 let decoded
 try{decoded=decodeURIComponent(url.replaceAll('+',' '))}catch{decoded=url}
 return [marker,'个人观点','入门岗位压力',original,...ids].some(x=>decoded.includes(x))
}
const page=async(b,url=base)=>{
 const c=await b.newContext({viewport:{width:390,height:844},locale:'zh-CN',isMobile:true,hasTouch:true,serviceWorkers:'block',reducedMotion:'reduce'})
 c.setDefaultTimeout(5000)
 c.setDefaultNavigationTimeout(30000)
 c.on('page',p=>{
   p.on('pageerror',()=>unsafe++)
   p.on('console',m=>{if(leaks(m.text()))unsafe++})
   p.on('framenavigated',f=>{if(leaks(f.url()))unsafe++})
 })
 await c.route('**/*',r=>{
   const req=r.request()
   if(req.url().startsWith('blob:'))return r.continue()
   if(!req.url().startsWith(url)||req.method()!=='GET'||leaks(req.url())||leaks(JSON.stringify(req.headers()))){unsafe++;return r.abort()}
   requests++;return r.continue()
 })
 return c.newPage()
}
function audit(v,i){
 const d=v.evidence.data
 ok(v.view===view(i)&&v.condition===condition(i)&&v.action==='initial'&&v.parent===null,'authorship')
 ok(v.question&&(i<7||v.question===original),'question')
 ok(d.stamp.batch.startsWith('c30d501ea409')&&d.stamp.retrieved.startsWith('2026-12-22'),'source')
 if(i>=7){
   ok(d.intent==='mean'&&d.order.join()==='CHN,JPN'&&d.total.n===[10,9,5][i-7]&&v.rank&&!!v.rolling===(i===7),'annual condition')
   ok((i===8?d.omit==='2016':!d.omit)&&!!d.origin===(i===9),'independent variant')
   ok(d.rows.map(r=>r.year).join()===Array.from({length:d.total.n},(_,n)=>2026-d.total.n+n).join(),'sample')
   approx(d.rows.reduce((s,r)=>s+r.a-r.b,0)/d.rows.length,d.total.gap)
   if(i<9)approx(d.total.gap,i===7?.12203387:-.10076910)
   else ok(d.rows.filter(r=>r.a>r.b).length===1,'years higher')
   return
 }
 ok(d.rule==='study/1'&&d.topic===['jobs','shares','prices','growth','growth','rates','rates'][i]&&
    d.year===[2023,2024,2020,2020,2020,2023,2023][i]&&d.alternate===[2,4,6].includes(i),'topic condition')
 ok(d.rows.length===(i===1?2:10)&&d.rows.every((r,k)=>r.year===d.start+k&&r.inputs.every(x=>!x||x.code&&x.vintage)),'input sequence')
 let index=100
 for(const r of d.rows){
   const [x,z,h,k]=r.inputs.map(t=>t?.value)
   if(!i||i>4){approx(z-x,r.a);if(k==null)ok(i===6&&r.year===2024&&r.b===null,'missing year');else approx(k-h,r.b)}
   if(i===1){approx(z*(1-x/100),r.a);approx(h-r.a,r.b)}
   if(i===2){index*=1+x/100;approx(index,r.b);approx(x,r.a)}
   if(i===3||i===4){approx(x,r.a);approx(i===3?h-z:z,r.b)}
 }
 const s=d.rows.find(r=>r.year===d.year)
 if(!i){
   const together=d.rows.filter(r=>r.a*r.b>0)
   ok(d.follow&&d.end===2025&&d.rows.filter(r=>r.a*r.b<0).length===1&&s.a===-.31&&s.b===.889,'job exception')
   ok(together.length===9&&together.filter(r=>Math.abs(r.b)>Math.abs(r.a)).length===8&&
     d.rows.filter(r=>Math.abs(r.b)<Math.abs(r.a)).map(r=>r.year).join()==='2021','direction and magnitude')
   approx(s.b-s.a,1.199)
 }
 if(i===1)ok(s.inputs.map(r=>r.value).join()==='4.59,64.91,61.931','share counterexample')
 if(i===2)ok(d.start===2013&&s.b.toFixed(2)==='108.54','base')
 if(i===3||i===4){
   const avg=k=>d.rows.reduce((a,r)=>a+r[k],0)/10
   const dev=(k,l)=>d.rows.reduce((a,r)=>a+(r[k]-avg(k))*(r[l]-avg(l)),0)
   ok((dev('a','b')/Math.sqrt(dev('a','a')*dev('b','b'))).toFixed(6)===(i===3?'-0.837679':'0.014879'),'r')
 }
 if(i>4)ok(d.rows.filter(r=>r.a>0).length===0&&d.rows.filter(r=>r.b!=null).length===(i===5?10:9),'rate groups')
}
const saveButton=(p,i)=>p.locator(i===1?'.laborShares .studySave:visible':i<7?'.studySave:visible':'.saveFinding:visible').first()
async function create(b){
 const p=await page(b)
 let before=[null,null,null]
 if(fs.existsSync(dir+'/partial')){
   before=read('partial')
   await p.goto(base)
   await inject(p,before)
 }
 const has=i=>docs(before).some(e=>e.versions[0].view===view(i))||i===1&&process.env.MP_SKIP_SHARES==='1'
 for(let i=0;i<10;i++){
   if(has(i)&&!([0,3,5,7].includes(i)&&!has(i+1)||i===7&&!has(9)))continue
   log('create',labels[i])
   if(i===0)await p.goto(base+'?story=jobs&country=CHN&year=2023&jobEnd=2025&jobFollow=1')
   if(i===1)await p.locator('.alsoCheck:visible').filter({hasText:'2023–2024'}).first().tap()
   if(i===2)await p.goto(base+'?story=prices&country=DEU&year=2020&topicEnd=2022&topicMode=1')
   if(i===3)await p.goto(base+'?story=growth&country=DEU&year=2020')
   if(i===5)await p.goto(base+'?story=rates&country=CHN&year=2023')
   if(i===4||i===6)await p.locator('.topicMode button').nth(1).tap()
   if(i===7){
     await p.goto(base)
     await p.locator('.askExamples [data-example=mean]:visible').first().tap()
     await p.locator('dialog.search .cmdPlan a.runPlan').first().tap()
     await p.locator('.tryYear').waitFor()
   }
   if(i===8)await p.locator('.tryYear').tap()
   if(i===9){if(await p.locator('.yearTrial').count())await button(p,'恢复原样本').tap();await p.locator('.tryFive').tap()}
   if(has(i))continue
   const dialog=p.locator('.jCompose')
   for(const cancel of [true,false]){
     stage=labels[i]+' open '+cancel
     await saveButton(p,i).tap()
     const field=dialog.locator('[name=view]')
     await field.waitFor()
     ok(await field.inputValue()===''&&await dialog.locator('[name=condition]').inputValue()==='','empty')
     ok((await dialog.innerText()).includes('c30d501ea409'),'preview evidence')
     if(i===0){
       const evidence=await dialog.innerText()
       ok(['8/9','1/10','差值变化','0.889','1.199'].every(t=>evidence.includes(t)),'job denominators and annual gap')
     }
     await field.fill(view(i));await dialog.locator('[name=condition]').fill(condition(i))
     if(i>=7){
       if(i===7)await dialog.locator('[name=rolling]').check()
       else ok(!await dialog.locator('[name=rolling]').count(),'rolling protection')
       await dialog.locator('[name=rank]').check()
     }
     ok(same(before,await raw(p)),'pre-confirm write')
     if(cancel)await button(dialog,'取消').click()
     else await dialog.locator('button[type=submit]').click()
     await dialog.waitFor({state:'hidden'})
     if(cancel)ok(same(before,await raw(p)),'cancel write')
   }
   const after=await raw(p),all=docs(after)
   ok(all.length===docs(before).length+1,'one new entry')
   const added=all.find(x=>x.versions[0].view===view(i))
   ok(added&&added.versions.length===1&&all.every(x=>x===added||docs(before).some(y=>same(x,y))),'immutable originals')
   if(i>=8)ok(after[0]===before[0],'original bytes')
   ids.push(added.id,added.versions[0].id)
   stage=labels[i]+' audit'
   audit(added.versions[0],i);write('partial',after)
   log('PASS cancel, confirm, identity and recompute',labels[i])
   before=after
 }
 if(docs(before).length<10){log('PARTIAL · awaiting failed saves',docs(before).length);return}
 const progress=fs.existsSync(dir+'/progress')?read('progress'):before
 if(progress!==before)await inject(p,progress)
 await p.goto(base+journal)
 await p.reload()
 await revise(p,before,progress)
}
const cardAt=(p,i)=>p.locator('.savedFinding').filter({has:p.locator('blockquote').filter({hasText:view(i)})})
async function revise(p,before,progress){
 await p.waitForFunction(()=>document.querySelectorAll('.savedFinding').length===10)
 ok(same(progress,await raw(p)),'reload')
 for(let i=0;i<10;i++){
   if(docs(progress).some(e=>e.versions[0].view===view(i)&&e.versions.length===2))continue
   stage='revise '+labels[i]
   const card=cardAt(p,i),check=card.locator('.findingCheck')
   await button(check,'修订判断').click()
   const field=check.locator('[name=view]')
   ok(await field.inputValue()===view(i)&&await check.locator('[name=condition]').inputValue()===condition(i),'authored fields')
   await field.fill(view(i)+' v2')
   await check.locator('[type=submit]').tap()
   await card.locator('.findingHistory').waitFor()
   const all=docs(await raw(p)),entry=all.find(e=>e.versions[0].view===view(i))
   const [first,next]=entry.versions
   ok(docs(before).some(e=>e.id===entry.id&&same(e.versions,[first]))&&entry.versions.length===2&&next.parent===first.id&&next.action==='revise'&&next.view===view(i)+' v2'&&
     ['evidence','condition','question','rolling','rank','track'].every(k=>same(first[k],next[k])),'revision chain')
   ids.push(next.id)
   write('progress',await raw(p))
   log('PASS reload and revision',labels[i])
 }
 const final=await raw(p)
 ok(new Set(docs(final).flatMap(e=>[e.id,...e.versions.map(v=>v.id)])).size===30,'ID collision')
 write('revised',final)
 await backup(p,final,'A','download')
}
async function backup(p,final,tag,filename){
 const t=p.locator('.localTransfer')
 if(!(await t.evaluate(el=>el.open)))await t.locator('summary').click()
 for(const i of [1,5,6])await t.locator('[type=checkbox]').nth(i).check()
 const event=p.waitForEvent('download')
 await button(t,'导出迁移文件').click()
 const data=fs.readFileSync(await (await event).path()),{parts}=JSON.parse(data)
 ok(Object.keys(parts).length===3&&groups.every((k,i)=>enc(parts[k])===final[i]),'download integrity')
 fs.writeFileSync(path.join(dir,filename),data,{mode:0o600})
 log('PASS',tag,'selected 3 partitions · 10 entries · 20 versions · file byte comparison')
 return data.toString('utf8')
}
;(async()=>{
 const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
 try{
   log('Chrome',b.version(),port)
   if(steps.includes('create'))await create(b)
   for(const name of steps.filter(k=>k!=='create')){
     const saved=read('revised')
     ids=docs(saved).flatMap(e=>[e.id,...e.versions.map(v=>v.id)])
     const file=fs.readFileSync(dir+(name==='webkit'?'/returned':'/download'),'utf8')
     await ({transfer,rollback,webkit,faults,updates})[name](b,saved,file)
   }
   ok(!unsafe,'unsafe request or page fault')
   log('PASS isolated, local requests',requests,'zero outbound, zero markers or private IDs')
 }finally{await b.close()}
})().catch(e=>{console.error('FAIL',stage,e.name,e.message.length<55&&!leaks(e.message)?e.message:'unexpected interaction',e.stack.split('\n').filter(t=>t.includes('check_clarity_roundtrip.cjs:')).map(t=>t.split('cjs:').pop()).join());process.exitCode=1})

function checkRecord(p,i){return p.locator('.savedFinding').filter({has:p.locator('blockquote').filter({hasText:view(i)+' v2'})})}
async function reopen(p,bytes,indices,tag,start=0){
 for(const [k,i] of indices.entries()){
   if(k<start)continue
   stage=tag+' '+labels[i]
   const card=checkRecord(p,i),v=docs(bytes).find(r=>r.versions[0].view===view(i)).versions[1],d=v.evidence.data
   await card.waitFor()
   const reopen=card.locator('a:visible').filter({hasText:/按原条件重开/}).first()
   ok(!leaks(await reopen.getAttribute('href')),'private link')
   const t=await card.textContent()
   ok(t.includes(v.question)&&t.includes(v.condition)&&t.includes('v2')&&t.includes('c30d501ea409'),'visible record')
   await reopen.click()
   await saveButton(p,i).waitFor()
   const u=new URL(p.url()).searchParams
   if(i>=7){
     ok(u.get('mp_goal')==='mean'&&u.get('cmp_through')==='2025'&&u.get('cmp_from')===(i===9?'2021':'2016'),'exact annual bounds')
     if(i===8)ok(u.get('mp_v')==='2'&&u.get('mp_omit')==='2016'&&u.get('mp_sample')===Array.from({length:10},(_,j)=>2016+j).join(),'exclusion')
     else ok(!u.has('mp_omit')&&(i===7?u.get('mp_v')==='1':u.get('mp_n')==='5'&&u.has('mp_origin')),'goal')
     const headline=await p.locator('#cmp-finding').innerText()
     for(const token of [['1.45%','1.32%'],['1.38%','1.48%'],['0.69%','2.29%']][i-7])ok(headline.includes(token),'headline '+token)
   }else if(i===1)ok((await p.locator('.shareFocus').innerText()).includes('61.931%'),'share')
   else{
     ok(u.get('story')===d.topic&&u.get('country')===d.country&&u.get('year')===String(d.year)&&
        (i===0?u.get('jobEnd')==='2025'&&u.get('jobFollow')==='1':(u.get('topicMode')==='1')===d.alternate),'topic filters')
     if(i===0)ok((await p.locator('.storyAnswer').innerText()).includes('0.889'),'split')
   }
   await saveButton(p,i).click()
   const dialog=p.locator('.jCompose')
   await dialog.waitFor()
   const shown=await dialog.textContent()
   ok(shown.includes('c30d501ea409')&&shown.includes('n = '+(d.total?.n??d.rows.filter(r=>r.a!==null&&r.b!==null).length)),'current n')
   if(!i&&tag!=='B')ok(shown.includes('8/9')&&shown.includes('1.199')&&shown.includes('差值变化'),'new reading')
   for(const r of d.rows)for(const n of i<7?r.inputs.filter(Boolean).map(x=>x.value):[r.a,r.b])ok(shown.includes(n+'%'),'reopened readings')
   await button(dialog,'取消').click()
   await p.goBack()
   await card.waitFor()
   ok(same(bytes,await raw(p)),'reread history')
   log('PASS',tag,'reopen',labels[i],d.rows.length,'rows, n =',d.total?.n??d.rows.filter(r=>r.a!=null&&r.b!=null).length,'and both versions unchanged')
 }
}
const t=p=>p.locator('.localTransfer')
async function preview(p,file,invalid=false){
 await t(p).locator('input[type=file]').setInputFiles({name:'synthetic.json',mimeType:'application/json',buffer:Buffer.from(file)})
 if(invalid){await t(p).getByText(/文件损坏/).first().waitFor();return}
 await t(p).locator('.transferPreview').waitFor()
 return t(p).locator('.transferPreview p').evaluateAll(nodes=>nodes.map(e=>e.textContent.split(' · ').pop()))
}
const confirm=p=>button(t(p),'仅恢复新增项')
const cancel=p=>button(t(p),'取消')
async function transfer(b,bytes,file,url=base,tag='transfer'){
 stage='empty '+tag
 const p=await page(b,url)
 await p.goto(url+journal)
 await t(p).locator('summary').click()
 ok((await raw(p)).every(v=>!v),'nonempty')
 let counts=await preview(p,file)
 ok(counts.join()==='1 / 0 / 0 / 0,1 / 0 / 0 / 0,8 / 0 / 0 / 0','preview')
 await cancel(p).click()
 ok((await raw(p)).every(v=>!v),'cancel import')
 counts=await preview(p,file)
 ok(counts.join()==='1 / 0 / 0 / 0,1 / 0 / 0 / 0,8 / 0 / 0 / 0','preview')
 ok((await raw(p)).every(v=>!v),'premature')
 await confirm(p).click()
 await t(p).getByText(/已读回核对/).waitFor()
 await p.reload()
 await p.waitForFunction(()=>document.querySelectorAll('.findingHistory').length===10)
 const after=await raw(p)
 ok(same(after,bytes),tag+' integrity')
 log('PASS',tag,url,'empty, no writes before consent or after cancellation, restore and reload 10, byte-identical')
 await reopen(p,after,labels.map((_,i)=>i),tag,Number(process.env['MP_'+tag+'_FROM']||0))
 return p
}
async function rollback(b,bytes,file){
 // Clarity already understands all three partitions. Exercise its actual
 // file preview, consent and export, not an injection of A into B or C.
 let relayed
 if(!fs.existsSync(dir+'/relayed')){
   const p=await transfer(b,bytes,file,old,'B')
   relayed=await backup(p,await raw(p),'B','relayed')
   await p.context().close()
 }else relayed=fs.readFileSync(dir+'/relayed','utf8')
 const fromB=groups.map(k=>enc(JSON.parse(relayed).parts[k]))
 ok(same(fromB,bytes),'B changed a document')
 const q=await transfer(b,fromB,relayed,base,'C')
 ok(same(bytes,await raw(q)),'C')
 await backup(q,fromB,'C','returned')
 log('PASS A → B → C, each hop uses previous browser download and verifies all ten subjects')
}
// Isolated synthetic public updates, compared with an actual saved A judgment.
// No writes to the server, fixtures or user's profile.
async function updates(b,bytes){
 const d=docs([bytes[0]])[0].versions[0].evidence.data
 const fixed=d.rows.reduce((n,r)=>n+r.a-r.b,0)/10
 const rolling=diff=>(10*fixed-(d.rows[0].a-d.rows[0].b)+diff)/10
 const p=await page(b)
 await p.goto(base+'?story=prices&country=DEU')
 const onlyMean=[bytes[0],null,null]
 await inject(p,onlyMean)
 const states=['same','waiting','continued','reversed','incompatible']
 let mode
 await p.route(base+'api/overview?*',async route=>{
   const response=await route.fetch(),json=await response.json()
   json.batch_id='a'.repeat(63)+states.indexOf(mode)
   if(mode!=='same'&&mode!=='incompatible')json.retrieved=json.retrieved.replace(/^2026/,'2027')
   for(const [i,iso] of d.order.entries()){
     const card=json.economies.find(x=>x.iso===iso).cards.find(c=>c.indicator_id===d.metric)
     if(mode==='incompatible'){card.latest.source.system='different';continue}
     if(mode==='same'||mode==='waiting'&&i)continue
     const point={...card.points.at(-1),period:'2026-01-01',value:i?1:mode==='reversed'?0:3}
     card.points.push(point)
     Object.assign(card.latest,{period:point.period,value:point.value,value_display:String(point.value)})
   }
   requests++
   return route.fulfill({response,json,headers:{...response.headers(),'x-macropulse-batch':json.batch_id}})
 })
 for(const k of states.slice(Number(process.env.MP_UPDATES_FROM||0))){
   mode=k;stage='annual '+mode
   await p.reload()
   const a=p.locator('.storySheet .resumeFinding')
   await a.waitFor()
   const t=await a.innerText()
   const message={same:'新批次 · 已核对，数据未变',waiting:'仅一方更新',incompatible:'来源或口径不可比',
     continued:'滚动至 2026',reversed:'滚动至 2026'}[mode]
   ok(t.includes(message),'status')
   if(mode==='continued'||mode==='reversed'){
     const next=rolling(mode==='continued'?2:-1)
     ok(t.includes(fixed.toFixed(2)+' → '+next.toFixed(2)),'mean gap')
     ok((next<0)===t.includes('核对原判'),'triggered rank reversal')
     log('PASS',mode,'n=10, original',fixed.toFixed(5),'rolling',next.toFixed(5))
   }else log('PASS',mode,message)
   ok(!leaks(await a.evaluate(el=>el.outerHTML))&&same(onlyMean,await raw(p)),'read-only local review')
 }
}
async function faults(b,bytes,file){
 const p=await page(b)
 await p.goto(base+journal)
 await t(p).locator('summary').click()
 const mask=async(k,reason)=>p.evaluate(([key,reason])=>{
   const set=Storage.prototype.setItem
   Storage.prototype.setItem=function(k,v){
     if(k===key){Storage.prototype.setItem=set;throw new DOMException('error',reason)}
     return set.call(this,k,v)
   }
 },[keys[k],reason])
 if(!process.env.MP_FAULT_TAIL){
 const oldFile=JSON.parse(file)
 delete oldFile.parts.studies
 oldFile.manifest.length=5
 stage='prior format denial'
 await preview(p,enc(oldFile))
 await mask(0,'SecurityError')
 await confirm(p).click()
 await t(p).getByText(/未完成/).waitFor()
 ok(same(await raw(p),[null,bytes[1],null]),'blocked')
 log('PASS prior 5-section format, blocked original, independent contrast')
 stage='quota'
 await preview(p,file)
 await mask(2,'QuotaExceededError')
 await confirm(p).click()
 await t(p).getByText(/未完成/).waitFor()
 ok(same(await raw(p),[bytes[0],bytes[1],null]),'quota')
 log('PASS quota retry preserves complete partitions')
 const q=await p.context().newPage()
 await q.goto(base+journal)
 await t(q).locator('summary').click()
 for(const a of [p,q])await preview(a,file)
 await p.evaluate(key=>new Promise(ready=>{navigator.locks.request(key,()=>new Promise(done=>{window.release=done;ready()}))}),keys[2])
 stage='race'
 try{
   await Promise.all([p,q].map(a=>confirm(a).click()))
   await p.waitForFunction(async key=>(await navigator.locks.query()).pending.filter(l=>l.name===key).length===2,keys[2],{polling:50})
 }finally{await p.evaluate(()=>window.release())}
 const result=await Promise.all([p,q].map(async a=>{
   await t(a).locator('.transferPreview').waitFor({state:'hidden'})
   return t(a).getByRole('status').innerText()
 }))
 ok(result.filter(t=>t.includes('未完成')).length===1&&result.every(t=>t.includes('已读回核对'))&&same(bytes,await raw(q)),'one writer')
 log('PASS two Web Lock contenders one winner, one rejected')
 await q.close()
 }else await inject(p,bytes)
 for(const kind of ['duplicate','same id','cross archive','broken','altered input']){
   if(process.env.MP_FAULT_TAIL&&kind!=='altered input')continue
   stage=kind
   const x=JSON.parse(file)
   const item=x.parts.studies[0]
   if(kind==='same id')item.versions[0].view='other'
   if(kind==='cross archive'){item.id=x.parts.findings[0].id;delete x.parts.findings}
   if(kind==='altered input')x.parts.studies.find(r=>r.versions[0].evidence.data.topic==='jobs').versions[0].evidence.data.rows[0].a=12
   const invalid=kind==='broken'
   const counts=await preview(p,kind==='broken'?'{"bad"':enc(x),invalid)
   if(!invalid){
     ok(counts.at(-1)===(kind==='duplicate'?'0 / 8 / 0 / 0':kind==='altered input'?'0 / 7 / 0 / 1':'0 / 7 / 1 / 0')&&await confirm(p).isDisabled(),'preview locked')
     await cancel(p).click()
   }
   ok(same(bytes,await raw(p)),'source changed')
   log('PASS',kind,'originals unchanged')
 }
 const z=await page(b)
 await z.goto(base+'?story=jobs&country=CHN&year=2023')
 await saveButton(z,0).click()
 const d=z.locator('.jCompose')
 await d.locator('textarea[name=view]').fill(view(0))
 await z.evaluate(k=>{const s=Storage.prototype.setItem;Storage.prototype.setItem=function(key,value){if(key===k)throw new DOMException('error','QuotaExceededError');return s.call(this,key,value)}},keys[2])
 await d.locator('button[type=submit]').click()
 await d.locator('[role=alert]').waitFor()
 ok((await raw(z)).every(v=>!v)&&await d.locator('[name=view]').inputValue()===view(0),'failure safe')
 await z.reload()
 ok((await raw(z)).every(v=>!v),'close')
 log('PASS compose failure keeps edit, leaving writes nothing')
}
async function webkit(_,bytes,file){
 const r=spawnSync('/usr/bin/swift',[__dirname+'/check_clarity_webkit.swift',port],{input:file,encoding:'utf8',timeout:180000})
 console.log(r.stdout)
 ok(r.status===0&&!r.error&&r.stdout.includes('PASS Chrome to nonpersistent macOS WebKit'),'WebKit readback')
}
