import { useLanguage } from '../shared/Language.tsx'

// A jump within a study must keep the chart, selected observation and any
// open evidence intact. Target the heading so Tab continues into that study.
export function BackToChart(){
  const {zh}=useLanguage()
  return <button className="chartBack" onClick={e=>{
    if(location.hash&&history.state?.chartJump===location.hash&&e.currentTarget.closest('[id]')?.id===location.hash.slice(1)){
      history.back()
      return
    }
    const heading=document.querySelector<HTMLElement>('.feature h1')
    heading?.focus({preventScroll:true})
    heading?.scrollIntoView({block:'start'})
  }}>↑ {zh?'回到图表':'Back to chart'}</button>
}
