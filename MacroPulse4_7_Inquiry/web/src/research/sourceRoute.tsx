import { useLanguage } from '../shared/Language.tsx'

// Link construction is needed on every page, archive readers only on demand.
export const reviewRoute='?page=research&review=1'
export type DailyRef={edition:string,kind:'entry'|'idea',id:string}
export const sourceKeys=['edition','record','idea','linkedIdea']
export function sourceFields(params:URLSearchParams){
  return Object.fromEntries([...params].filter(([k])=>sourceKeys.includes(k)))
}
export function hasSource(params:URLSearchParams){return sourceKeys.some(k=>params.has(k))}
export function evidenceHref(ref:DailyRef,linkedIdea?:string){
  return '?'+new URLSearchParams({page:'research',edition:ref.edition,[ref.kind==='entry'?'record':'idea']:ref.id,...(linkedIdea?{linkedIdea}:{})})
}

export function BackgroundNote(){
  const {zh}=useLanguage()
  const source=sourceFields(new URLSearchParams(location.search))
  return <div className="sourceBanner">
    <span>{zh?'日报线索 · 仅作背景，不能替代原始证据':'Daily context only · Cannot replace the original evidence'}</span>
    <a href={'?'+new URLSearchParams({daily:'1',...source})}>{zh?'回到原资料':'Return to source'}</a>
    <a href={'?'+new URLSearchParams({page:'research',...source})}>{zh?'研究这个问题':'Research this question'}</a>
  </div>
}
