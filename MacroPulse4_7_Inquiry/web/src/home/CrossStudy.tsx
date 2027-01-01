import { SaveCross } from '../workspace/SaveStudy.tsx'
import { useLayoutEffect, useState } from 'react'
import { Dialog } from '../app/Panels.tsx'
import { navigate } from '../app/workspaceRoutes.ts'
import { download } from '../comparison/comparisonFormat.ts'
import { Flag } from '../shared/Flag.tsx'
import { useLanguage } from '../shared/Language.tsx'
import type { Snapshot } from '../shared/model.ts'
import { cross, crossHref, crossInput, crossIssues, nearestCross, type Cross, type CrossRow, type Mode } from './cross.ts'
import { storyHref } from './storyRoute.ts'
import './cross.css'

function save(s:Snapshot,x:Cross){
  download(x.country+'-'+x.year+'-'+x.mode,s,[
    ['country','reference','rule','version','all','comparable','hits','match','dU_pp','dY_pp','dY_minus_dU_pp','provider',
      ...['U0','U1','Y0','Y1'].flatMap(label=>['year','code','pct','vintage','issue'].map(k=>label+'_'+k))],
    ...x.rows.map(r=>[r.iso,x.country,x.mode,x.version,x.rows.length,x.n,x.hits?.length??null,
      r.match===null?null:Number(r.match),r.du,r.dy,r.dg,'world_bank',
      ...r.cells.flatMap(c=>[c.year,c.code,c.value,c.vintage,c.issue])])
  ])
}

const digits=(v:number)=>+v.toFixed(3)===v?v.toFixed(3):String(v)
const signed=(v:number|null)=>v===null?'—':(v>0?'+':v<0?'−':'')+digits(Math.abs(v))

type Props={snapshot:Snapshot}
export default function CrossStudy({snapshot}:Props){
  const {zh,tr}=useLanguage()
  const [share,setShare]=useState('')
  const q=crossInput(snapshot,new URLSearchParams(location.search))
  const data=q&&cross(snapshot,q.country,q.year,q.mode)
  const {crossFrom,crossDetail,crossPrior}=history.state??{}
  const back=()=>history.back()
  const original=q?storyHref(q.country,q.year)+q.lens:'?story=jobs'
  const leave=()=>crossFrom?back():navigate(original)
  useLayoutEffect(()=>{
    if(!crossFrom||crossDetail||history.state?.restoreCompare)return
    // Announce the new public task before tabbing through the two rules.
    const heading=document.querySelector<HTMLElement>('.crossStudy h1')
    heading?.focus({preventScroll:true})
  },[])
  useLayoutEffect(()=>{
    function key(e:KeyboardEvent){
      if(e.key==='Escape'&&!e.defaultPrevented&&!e.isComposing&&!e.repeat&&
        !document.querySelector('dialog[open]')&&!(e.target instanceof HTMLSelectElement)){
        e.preventDefault()
        leave()
      }
    }
    window.addEventListener('keydown',key)
    return ()=>window.removeEventListener('keydown',key)
  })
  const backButton=<button onClick={leave}>← {crossFrom?(zh?'返回上一步':'Back'):(zh?'查看就业图':'Jobs chart')}</button>
  if(!q||!data)return <div role="alert" className="crossStudy">{backButton}
    <p>{zh?'请核对链接、参照、年份与样本清单。':'Check the link, reference, year and sample list.'}</p>
    <a href="?story=jobs">{zh?'重新选择':'Start again'}</a></div>
  const {country,year,lens,mode,target,pin}=q
  const {rows,n,hits}=data
  const batch=snapshot.batch_id
  const located=history.state?.crossViewed||target
  const href=crossHref(country,year,mode,located,lens,batch)
  if(pin&&pin!==batch)return <div role="alert" className="crossStudy">{backButton}
    <p>{zh?'资料批次不同，无法还原旧读数。':'Different batch. Original values unavailable.'} {pin.slice(0,12)} → {batch.slice(0,12)}</p>
    <a href={href}>{zh?'用本批重算':'Recalculate with this batch'}</a></div>
  const ref=rows[0],point=rows.find(r=>r.iso===target)
  const detail=point&&crossDetail===target
  const vintage=point&&point.cells.every(c=>c.vintage===point.cells[0].vintage)?point.cells[0].vintage:null
  const name=(iso:string)=>tr(snapshot.economies.find(e=>e.iso===iso)?.name??iso)
  const direction=(v:number)=>(zh?['降','持平','升']:['down','flat','up'])[Math.sign(v)+1]
  const unit=zh?'百分点':'pp'
  const labels=zh?['总体','青年','青年减总体']:['Total','Youth','Youth − total']
  const unavailable=zh?'不可比':'Unavailable'
  const issue=(code:string)=>(zh?['','缺值','记录冲突','口径不符','版本不符','批次不符']:
    ['','Missing','Conflict','Incompatible','Vintage','Batch'])[crossIssues.indexOf(code)]
  const rates=zh?'失业率':'Unemployment'
  const why=(row:CrossRow,rule:Mode=mode)=>row.du===null?row.cells.map((c,i)=>c.issue?
    c.year+' '+labels[i>>1]+' '+issue(c.issue):'').filter(Boolean).join(' · '):
    rule==='gap'?labels[2]+' '+direction(row.dg!):labels[0]+' '+direction(row.du)+' / '+labels[1]+' '+direction(row.dy!)
  const period=year-1+' → '+year
  const previous=crossPrior?.batch===batch&&cross(snapshot,crossPrior.country,crossPrior.year,crossPrior.mode)
  const moved=previous&&rows.reduce((result:string[][],r)=>{
    const old=previous.rows.find((v:CrossRow)=>v.iso===r.iso)
    if(old){
      if((r.du===null)!==(old.du===null))result[r.du===null?2:3].push(name(r.iso))
      if(previous.hits&&hits&&r.match!==old.match&&(r.match||old.match))result[r.match?0:1].push(name(r.iso))
    }
    return result
  },[[],[],[],[]]).map((list:string[],i:number)=>list.length?
    (zh?['加入','退出','转不可比','新可比']:['In','Out','No longer comparable','Now comparable'])[i]+' '+list.join(' / '):'').filter(Boolean).join(' · ')
  function change(iso:string,y:number,rule:Mode,windowQuery=y===year?lens:''){
    const state={...history.state,crossPrior:{country,year,mode,batch,lens},restoreCompare:undefined,crossDetail:undefined}
    history.replaceState(state,'',crossHref(iso,y,rule,target,windowQuery,batch))
    window.dispatchEvent(new PopStateEvent('popstate'))
    setShare('')
  }
  const years=[...new Set([year,...snapshot.economies.flatMap(e=>
    e.cards.find(c=>c.indicator_id==='unemployment_rate')?.points.map(p=>+p.period.slice(0,4))??[])])].sort((a,b)=>b-a)
  const nearest=hits?undefined:nearestCross(snapshot,country,year)
  function open(iso:string,id:string){
    setShare('')
    history.replaceState({...history.state,crossViewed:iso,restoreCompare:{selector:'#'+id,y:scrollY}},'')
    history.pushState({...history.state,crossDetail:iso,restoreCompare:undefined},'',crossHref(country,year,mode,iso,lens,batch))
    window.dispatchEvent(new PopStateEvent('popstate'))
  }
  function row(r:CrossRow){
    const {iso,du,dy,dg,match}=r
    const id='cross-'+iso
    const status=du===null?unavailable:!hits?(zh?'待核':'No reference'):
      iso===country?(zh?'参照':'Reference'):match?(zh?'符合':'Match'):(zh?'不符':'Other')
    const values=[du,dy,dg]
    const reason=why(r)
    return <button id={id} key={id} className="crossRow" aria-current={located===iso||undefined} data-match={match??'na'}
      onClick={()=>open(iso,id)} aria-label={[name(iso),period,rates,status,reason,
        ...values.map((v,i)=>labels[i]+' '+signed(v)+' '+unit),zh?'核对四格':'Check inputs'].join(' · ')}>
      <span><b><Flag iso={iso}/> {name(iso)}</b> <small>{status}</small></span>
      {values.map((v,i)=><span key={i} data-active={mode==='gap'?i===2:i<2}>
        <small>{labels[i]}</small>{signed(v)}</span>)}
      <span>{reason} →</span></button>
  }
  return <article className="crossStudy">
    <div className="crossTools">{backButton}
      <label>{zh?'参照':'Reference'} <select value={country} onChange={e=>change(e.target.value,year,mode)}>
        {snapshot.economies.map(e=><option key={e.iso} value={e.iso}>{tr(e.name)}</option>)}</select></label>
      <label>{zh?'年份':'Year'} <select value={year} onChange={e=>change(country,+e.target.value,mode)}>
        {years.map(y=><option key={y}>{y}</option>)}</select></label>
      <button onClick={async()=>{try{await navigator.clipboard.writeText(location.origin+'/'+href);setShare('ok')}catch{setShare(href)}}}>
        {share==='ok'?(zh?'已复制':'Copied'):(zh?'复制公开链接':'Copy public link')}</button>
    </div>
    {share&&share!=='ok'&&<input readOnly value={share} aria-label={zh?'公开链接':'Public link'} onFocus={e=>e.target.select()}/>}
    <h1 tabIndex={-1}>{name(country)} · {period} · {rates}{zh?'同年对照':' · Same-year comparison'}</h1>
    <div className="crossModes">
      {(['pair','gap'] as const).map((rule,i)=><button key={rule} data-mode={rule} aria-pressed={mode===rule}
        onClick={()=>{if(mode!==rule)change(country,year,rule)}}>
        {(zh?['两组方向','差值变化']:['Both directions','Gap change'])[i]}
        <small>{hits?why(ref,rule):unavailable}</small></button>)}
    </div>
    <div className="crossCounts" role="status" aria-atomic="true">
      <b>{hits?hits.length+'/'+n+' '+(zh?'符合，含参照':'match incl. reference')+' · '+
        (n===1?(zh?'只有参照可比':'Only reference comparable'):(zh?'另有 '+(hits.length-1)+' 个':(hits.length-1)+' others')):
        (zh?'参照不可比':'Reference unavailable')+' · '+why(ref)}</b>
      <span>{zh?'全部 '+rows.length+' · 可比 '+n+' · 缺口 '+(rows.length-n):
        rows.length+' total · '+n+' comparable · '+(rows.length-n)+' excluded'}</span>
      {moved&&<strong>{moved}</strong>}
    </div>
    {nearest&&<button onClick={()=>change(country,nearest,mode)}>{zh?'最近可比年':'Nearest comparable year'} {nearest} →</button>}
    {previous&&<button onClick={()=>change(previous.country,previous.year,previous.mode,crossPrior.lens)}>↶ {zh?'撤回切换':'Undo switch'}</button>}
    <small>{zh?'年变化（百分点） · 选一行看原值':
      'Annual changes (pp) · Select a row for inputs'}</small>
     {point&&point!==ref&&!detail&&<button id="crossTarget" onClick={()=>open(point.iso,'crossTarget')}>
      <Flag iso={point.iso}/> {name(point.iso)} · {why(point)} · {labels[2]} {signed(point.dg)} {unit} →</button>}
    <div className="crossTools">
      <SaveCross data={data} target={located}/>
      <button onClick={()=>save(snapshot,data)}>{zh?'下载全样本 CSV':'All rows · CSV'} ↓</button>
    </div>
    <div className="crossHeads" aria-hidden="true"><span>{zh?'经济体':'Economy'}</span>
      {labels.map(v=><span key={v}>{v}</span>)}<span>{zh?'判据及核对':'Rule & inputs'}</span></div>
    {rows.map(r=>row(r))}
    <small>{zh?'世界银行 · 读取于':'World Bank · Read'} {snapshot.retrieved.slice(0,10)} · {batch.slice(0,12)}</small>
    <p>{zh?'按原值比较升、平、降。差值变化 = 青年年差 − 总体年差，保留正负。十年分组不筛选同年样本。':
      'Up, flat or down at full precision. Signed gap change = youth change − total change. Decade highlights do not filter this sample.'}</p>
    {detail&&<Dialog kind="crossProof" title={name(target)+' · '+period} close={back}>
      <h3>{rates} · {why(point)}</h3>
      <table><thead><tr><th>{rates}</th><th>{year-1}</th><th>{year}</th><th>{unit}</th></tr></thead>
        <tbody>{[point.du,point.dy].map((v,i)=><tr key={i}><th scope="row">{labels[i]}</th>
          {point.cells.slice(i*2,i*2+2).map(c=><td key={c.year}>{c.value===null?'—':digits(c.value)+'%'}
            <small>{issue(c.issue)} {!vintage&&c.vintage}</small></td>)}<td>{signed(v)}</td></tr>)}</tbody></table>
      {point.dg!==null&&<p>{labels[2]} · {signed(point.dy)} − ({signed(point.du)}) = <b>{signed(point.dg)} {unit}</b>
        {point.du!<point.dy!&&point.dy!<0&&(zh?'。两率都降，总体降幅更大，差值仍上升。':'. Both fell. Total fell further, so the gap rose.')}</p>}
      <p>{zh?'世界银行 · 国际劳工组织模型估计。各占本组劳动力的百分比，青年为 15–24 岁。':
        'World Bank · ILO model estimates. Percent of each labour force, youth ages 15–24.'}</p>
      <small>{point.cells[0].code} / {point.cells[2].code} · {vintage&&((zh?'来源版本 ':'Vintage ')+vintage+' · ')}{zh?'读取于':'Read'} {snapshot.retrieved.slice(0,10)} · {batch.slice(0,12)}</small>
      <div className="crossTools">
        {target!==country&&<button onClick={()=>{history.replaceState({...history.state,crossFrom:true},'');change(target,year,mode);window.scrollTo(0,0)}}>
          {zh?'设为参照':'Set as reference'} · {name(target)}</button>}
        <a id={'study-'+target} href={storyHref(target,year)+lens}>{zh?'在专题继续':'Open study'} · {name(target)} →</a>
        <button onClick={back}>{zh?'返回对照':'Back to list'}</button>
      </div>
    </Dialog>}
  </article>
}
