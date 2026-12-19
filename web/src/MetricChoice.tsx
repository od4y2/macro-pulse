import { useEffect, useId, useRef, useState } from 'react'
import { Activity, Check, ChevronDown, Landmark, LayoutGrid, TrendingUp, UsersRound } from 'lucide-react'
import { useLanguage } from './Language.tsx'
import { metrics, type Card, type Metric } from './model.ts'

const groups = [
  {name:'Growth and prices', Icon:TrendingUp, tone:'gdp_real_growth',
    ids:['gdp_real_growth','cpi_inflation','gdp_real_level','gdp_real_level_usa']},
  {name:'Rates and finance', Icon:Landmark, tone:'policy_rate',
    ids:['policy_rate','policy_rate_international','account_ownership_pct','digital_payments_made_pct']},
  {name:'Employment and education', Icon:UsersRound, tone:'unemployment_rate',
    ids:['unemployment_rate','youth_unemployment_rate','tertiary_enrollment','neet_rate']},
  {name:'Health and connectivity', Icon:Activity, tone:'cpi_inflation',
    ids:['health_expenditure_pct_gdp','internet_users_pct','mobile_subscriptions_per100']},
] as const

const fixed:Metric[] = ['gdp_real_growth','cpi_inflation','unemployment_rate']
const compact:Partial<Record<Metric,string>> = {
  gdp_real_growth:'GDP growth', gdp_real_level:'GDP (constant LCU)',
  neet_rate:'Youth NEET rate', policy_rate_international:'Policy rate (intl.)',
}

export function MetricChoice({cards,metric,choose}:{
  cards:Card[], metric:Metric, choose:(id:Metric)=>void
}) {
  const {tr,zh}=useLanguage()
  const [expanded,setExpanded]=useState(false)
  const root=useRef<HTMLDivElement>(null)
  const toggle=useRef<HTMLButtonElement>(null)
  const libraryId=useId()
  const catalog=new Map(cards.map(c=>[c.indicator_id,c]))
  // Only the suggested shortcut varies by coverage. Honor an explicit selection even without data.
  const rate:Metric=!catalog.get('policy_rate')?.latest && catalog.get('policy_rate_international')?.latest
    ? 'policy_rate_international' : 'policy_rate'
  const shortcuts=[...fixed,fixed.includes(metric)?rate:metric]
  const all=zh?'全部 '+cards.length+' 项':'All '+cards.length

  useEffect(()=>{
    if(!expanded)return
    function outside(event:MouseEvent){
      if(!root.current?.contains(event.target as Node))setExpanded(false)
    }
    // Wait for click so collapsing the in-flow panel cannot move a pointer's target.
    document.addEventListener('click',outside)
    return ()=>document.removeEventListener('click',outside)
  },[expanded])

  function close(){
    setExpanded(false)
    toggle.current?.focus({preventScroll:true})
  }
  function item(id:Metric,quick=false){
    const card=catalog.get(id)
    if(!card)return null
    const full=tr(metrics[id].label)
    const label=quick && compact[id]?tr(compact[id]):full
    const active=id===metric
    return <button type="button" key={id} data-metric={id} aria-pressed={active}
      title={label!==full?full:undefined}
      onClick={()=>{
        if(quick)setExpanded(false)
        else close()
        choose(id)
      }}>
      <span>{label}</span>
      {!card.latest && <small>{tr('No data')}</small>}
      {!quick && active && <Check size={17} strokeWidth={2.5} aria-hidden="true"/>}
    </button>
  }

  return <div className="metricChoice" ref={root} onKeyDown={event=>{
    if(event.key==='Escape' && expanded){ event.preventDefault(); close() }
    if((event.metaKey || event.ctrlKey) && event.key.toLowerCase()==='k')setExpanded(false)
  }}>
    <div className="metricStrip">
      <div className="metricQuick" role="group" aria-label={tr('Quick indicators')}>
        {shortcuts.map(id=>item(id,true))}
      </div>
      <button className="metricAll" type="button" ref={toggle}
        aria-controls={libraryId} aria-expanded={expanded}
        aria-label={all+(zh?'指标':' indicators')} onClick={()=>setExpanded(!expanded)}>
        <LayoutGrid size={15} aria-hidden="true"/>{all}<ChevronDown size={15} aria-hidden="true"/>
      </button>
    </div>
    <div className="metricLibrary" id={libraryId} hidden={!expanded} role="group" aria-label={tr('Indicator')}>
      {groups.map(({name,Icon,tone,ids})=>ids.some(id=>catalog.has(id)) &&
        <div className="metricGroup" key={name} role="group" aria-label={tr(name)}>
          <h3><span style={{background:metrics[tone].tint,color:metrics[tone].ink}}><Icon size={16} aria-hidden="true"/></span>{tr(name)}</h3>
          {ids.map(id=>item(id))}
        </div>)}
    </div>
  </div>
}
