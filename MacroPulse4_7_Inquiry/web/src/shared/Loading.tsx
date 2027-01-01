import { useLanguage } from './Language.tsx'
import './loading.css'

export type LoadingKind='index'|'study'|'chart'|'list'|'article'

// The same geometry is used while loading a view's code and its first data.
// Never draw fake observations, make placeholders focusable or animate the chart.
export function Loading({kind,label,spread=false}:{kind:LoadingKind,label?:string,spread?:boolean}){
  const {zh}=useLanguage()
  const params=spread?new URLSearchParams(location.search):null
  const tape=params&&(!params.size||params.get('story')==='home'||params.get('home')==='1')
  const lines=(n:number)=>Array.from({length:n},(_,i)=><i key={i}/>)
  return <div role="status" className="waitingView" data-layout={kind}>
    <span>{label??(zh?'正在加载…':'Loading…')}</span>
    {tape&&<div aria-hidden="true" className="waitingTape">{lines(4)}</div>}
    {kind==='index'?<div className="waitingIndex" aria-hidden="true">
      <div>{lines(4)}</div><i className="waitingTitle"/><i/><i/>
    </div>:<div aria-hidden="true" className={spread?'waitingSpread':undefined}>
      <div className="waitingBody">
        <i className="waitingTitle"/>
        {kind==='article'?lines(8):kind==='list'?lines(7):<>
          {lines(kind==='study'?3:1)}
          <i className="waitingPlot"/>
        </>}
      </div>
      {spread&&<div className="waitingSide">{lines(8)}</div>}
    </div>}
  </div>
}
