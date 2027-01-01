import { Loading } from '../../shared/Loading.tsx'
import { useState } from 'react'
import { useLanguage } from '../../shared/Language.tsx'
import { queryId, type Snapshot } from '../../shared/model.ts'
import { useQuery } from '../../shared/api.ts'
import { download } from '../studyDownload.ts'
import { PolicyResults, type PolicyRun } from './PolicyResults.tsx'
import { policyBase as base, policyLink } from '../studyLinks.ts'
const choices={
  clean:['同时生效 · 对照未受影响','Common adoption · Unexposed controls'],
  contaminated:['对照组也受处理','Exposed controls'],
  missing:['没有对照组','No controls'],
  staggered:['分期实施','Staggered adoption'],
  few:['独立地区太少','Too few regions'],
  shock:['同期差异冲击','Differential shock'],
  anticipation:['提前反应','Anticipation'],
  spillover:['外溢至其他地区','Spillovers'],
  incomplete:['地区记录缺失','Incomplete panel'],
}
type Case=keyof typeof choices
const cases=Object.keys(choices) as Case[]
const key=(name:Case)=>'macropulse.policy-demo-1.'+name
function read(name:Case){
  try{
    const raw=localStorage.getItem(key(name))
    if(!raw)return null
    const saved=JSON.parse(raw)
    return saved?.schema==='mp-policy-demo-1'&&saved.synthetic===true&&saved.scenario===name?raw:null
  }catch{return null}
}
export const savedPolicy=()=>cases.some(read)
export function PolicyShelf(){
  const {zh}=useLanguage()
  return <>{cases.filter(read).map(name=><div className="deskRow" key={name}>
    <a className="deskLink" href={base+name+'&archive=1'}>
      {zh?'合成数据方法练习 · 只读记录':'Synthetic exercise · Saved record'} · {choices[name][zh?0:1]}
    </a>
  </div>)}</>
}
export function PolicyStudy({snapshot}:{snapshot:Snapshot}){
  const {zh}=useLanguage()
  const params=new URLSearchParams(location.search)
  // Only the shell's desk can overlay a synthetic case. Other parameters
  // must still pass the exercise's strict allowlist.
  if(params.get('panel')==='desk'&&params.getAll('panel').length===1)params.delete('panel')
  const scenario=params.get('policy') as Case
  if(!Object.hasOwn(choices,scenario)||params.getAll('policy').length!==1||
    [...params.keys()].some(k=>!['page','guide','policy','archive'].includes(k))){
    return <p role="alert">{zh?'不支持该配置。仅可选择内置合成面板。':'Only built-in synthetic panels are supported.'} <a href={policyLink}>{zh?'返回合成数据练习':'Open synthetic exercise'}</a></p>
  }
  const archive=params.get('archive')==='1'
  return <Demo key={JSON.stringify([scenario,archive])} name={scenario} snapshot={snapshot} archive={archive}/>
}

function Demo({name,snapshot,archive}:{name:Case,snapshot:Snapshot,archive:boolean}){
  const {zh,tr}=useLanguage()
  const [saved,remember]=useState(()=>read(name))
  const [feedback,say]=useState('')
  const {data,loading,error}=useQuery<PolicyRun>(archive?null:'/api/research?policy='+name,queryId(snapshot))
  const run=data?.schema==='mp-policy-demo-1'&&data.synthetic===true&&data.scenario===name?data:null
  const serialized=run?JSON.stringify(run,null,2):''
  function save(){
    try{
      const prior=localStorage.getItem(key(name))
      if(!serialized||(prior!==null&&prior!==serialized))throw Error()
      localStorage.setItem(key(name),serialized)
      remember(serialized)
      say(zh?'本机工作台已保存合成样例。':'Synthetic case saved in Workspace.')
    }catch{say(zh?'存储不可用或旧版不同，未覆盖原记录。':'Storage unavailable or version mismatch. Original retained.')}
  }
  return <article className="factorStudy policyStudy">
    <div className="factorHead">
      <small>{zh?'合成数据方法练习　/　全部为模拟观测':'Methods exercise　/　Synthetic observations only'}</small>
      <h2>{zh?'地区就业政策如何比较？':'How can we compare a regional jobs policy?'}</h2>
      <p>{zh?'本例检验双重差分的计算和拒绝条件。模拟结果无法用来判断任何真实政策的效果。':'This checks difference-in-differences calculations and rejection rules. These simulated results do not establish the effects of a real policy.'}</p>
      <details className="policySpec">
        <summary>{zh?'估计对象、假设与真实资料缺口':'Estimand, assumptions and gaps in real data'}</summary>
        <p>{zh?'假定资格在第 0 年初统一生效，对照地区始终不受影响。每区等权，比较处理地区就业人口占比在实施三年内的平均变动与同期对照的差。参考期是实施前一年。':
          'Eligibility starts at the beginning of year 0. Controls remain untreated. Weight each region equally. Compare changes in employment-to-population ratios from year −1 to the three-year post average across groups.'}</p>
        <p>{zh?'识别要求未实施时两组平均变化平行，人口口径及样本稳定，无提前反应、差异冲击或外溢。政策前走势相近无法证明这些条件。地区独立是假设，分配层级更高时须重新划分聚类。':
          'Identification requires parallel untreated changes, stable coverage and definitions, no anticipation, differential shocks or spillovers. Similar pre-trends cannot prove these conditions. Cluster at the assignment level if regions are dependent.'}</p>
        <p>{zh?'当前数据只有经济体总量。真实评估还缺政策原文和生效范围、使用许可、同口径地区年度分子与分母、合格对照、同期事件记录及独立复算。分期实施需要另作设计。':
          'Available data are national aggregates. A real case needs original policy text and dates, rights to comparable regional counts and denominators, eligible controls, concurrent event records and independent replication. Staggered rollout requires a separate design.'}</p>
      </details>
      <div className="factorSetup">
        <label>{zh?'合成场景':'Synthetic scenario'}
          <select className="policyCase" value={name} onChange={e=>location.assign(base+e.target.value)}>
            {cases.map(k=><option value={k} key={k}>{choices[k][zh?0:1]}</option>)}
          </select>
        </label>
        <a className="policyCompute" href={base+name}>{zh?'按固定规则复算':'Recalculate'}</a>
        {saved&&<a className="policyStored" href={base+name+'&archive=1'}>{zh?'查看只读记录':'View saved record'}</a>}
      </div>
    </div>
    {archive?<section className="factorArchive"><h3>{zh?'只读 · 合成数据方法练习':'Read-only · Synthetic exercise'}</h3>
      <pre>{saved??(zh?'此地址未保存该记录。':'No record at this address.')}</pre>
    </section>:loading?<Loading kind="study" label={zh?'正在核对地区面板…':'Checking panel…'}/>:run?<div data-design={run.status}>
      <PolicyResults run={run}/>
      <div className="factorActions">
        <button className="policySave" onClick={save}>{zh?'保存演示':'Save demo'}</button>
        <button className="policyExport" onClick={()=>download('synthetic-policy-'+name,serialized)}>{zh?'导出合成面板和计算 · JSON':'Export synthetic panel and results · JSON'}</button>
      </div>
      {feedback&&<p role="status">{feedback}</p>}
    </div>:<p role="alert">{error?tr(error):zh?'样例版本不匹配，停止估计。':'Incompatible example. Estimation stopped.'}</p>}
  </article>
}
