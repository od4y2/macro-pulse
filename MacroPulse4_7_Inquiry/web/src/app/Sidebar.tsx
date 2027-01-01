import { homeStory, topicLabel } from '../home/storyRoute.ts'
import { Flag } from '../shared/Flag.tsx'
import { useLanguage } from '../shared/Language.tsx'
import { Fragment } from 'react'
import { Database, Globe2 } from 'lucide-react'
import { type Filter, type Snapshot } from '../shared/model.ts'
import { defaultCountries } from '../workspace/deskModel.ts'
import { destinations, sections, type Destination } from './navigation.ts'
import { type Panel } from './workspaceRoutes.ts'

export function Sidebar({snapshotDate,dataLabel,saved,economies,current,singleSeries,singleEconomy,activeCountry,visit,open,openEconomy}:{
  snapshotDate:string, dataLabel:string, saved:string[], economies:Snapshot['economies'],
  current:Destination, singleSeries:boolean, singleEconomy:boolean, activeCountry?:string,
  visit:(target:Destination)=>void, open:(target:Panel)=>void, openEconomy:(patch:Partial<Filter>)=>void
}){
  const {zh,tr}=useLanguage()
  const watchlist = saved.flatMap(iso=>economies.filter(c=>c.iso===iso))
  return <>
    <nav aria-label={zh?'主导航':'Main navigation'}>
      {sections.map(([heading,keys])=><Fragment key={heading}>
        <h4>{tr(heading)}</h4>
        {keys.map(key=>{
          const [name,Icon]=destinations[key]
          const shortcut=heading==='Analysis'
          const topic=key==='story'&&current==='story'?homeStory(new URLSearchParams(location.search)):null
          const label=topic&&topic!=='jobs'?(zh?'首页 · ':'Home · ')+topicLabel(new URLSearchParams(location.search),zh):key==='overview'?(zh?'数据探索':'Explore data'):tr(name)
          return <button key={key} data-view={shortcut?undefined:key} data-shortcut={shortcut?key:undefined}
            aria-label={shortcut?(zh?'打开':'Open ')+label:undefined}
            aria-haspopup={key==='desk'?'dialog':undefined} aria-current={current===key?'page':undefined}
            onClick={()=>visit(key)}><Icon/>{label}</button>
        })}
      </Fragment>)}
      <div className="divider"/>
      <div className="between"><h4>{tr("Watchlist")}{saved.join(',')===defaultCountries.join(',')&&<small>{zh?' · 默认':' · Default'}</small>}</h4><button className="icon" aria-label={tr("Browse economies")}
        title={tr(singleSeries?"Select an economy to star":"Browse economies")} aria-haspopup="dialog" onClick={()=>open('country')}><Globe2 size={16}/></button></div>
      {watchlist.map(e=><button key={e.iso} onClick={()=>openEconomy({country:e.iso})}
        title={singleEconomy?undefined:(zh?'查数据 · ':'Explore · ')+tr(e.name)} aria-current={e.iso===activeCountry||undefined}>
        <Flag iso={e.iso}/>{tr(e.name)}{e.iso===activeCountry && <i/>}
      </button>)}
      {!watchlist.length && <p>{tr("Star an economy to add it here.")}</p>}
    </nav>
    {singleSeries && <div className="railFoot">
      <button onClick={e=>{e.currentTarget.focus({preventScroll:true});open('sources')}} aria-haspopup="dialog"><Database/><span>{tr(dataLabel)}<small>{tr(snapshotDate)}</small></span></button>
    </div>}
  </>
}
