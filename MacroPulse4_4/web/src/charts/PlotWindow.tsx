import { reference } from './chartLink.ts'
import { plotPointers, type PlotTouch } from './plotPointer.ts'
import { useRef, useState, type PointerEvent, type KeyboardEvent } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { magnify, nearest, type Bounds } from './plotBounds.ts'
import './plotWindow.css'

export type ReturnFrame={from?:string,to?:string,period?:string}
export function usePlotWindow(size:number,initial=size-1,dates?:()=>string[],returnFrame?:ReturnFrame){
  const {zh}=useLanguage()
  const touch=useRef<PlotTouch|null>(null)
  const [saved]=useState(()=>{
    if(!dates)return
    if(returnFrame?.period){
      const times=dates(),cursor=times.indexOf(returnFrame.period)
      const a=returnFrame.from?times.indexOf(returnFrame.from):0
      const b=returnFrame.to?times.indexOf(returnFrame.to):size-1
      if(a>=0&&cursor>=a&&cursor<=b){
        return {crop:a<b&&(a>0||b<size-1)?[[a,b] as Bounds]:[],cursor}
      }
    }
    if(!location.search.includes('mp_ref='))return
    const r=reference(new URLSearchParams(location.search))
    if(!r)return
    const times=dates(),a=times.indexOf(r[1]),b=times.indexOf(r[2])
    if(a<0||b<a)return
    return {crop:a<b&&(a>0||b<size-1)?[[a,b] as Bounds]:[],cursor:r[4]?times.indexOf(r[4]):-1}
  })
  const [history,set]=useState<Bounds[]>(saved?.crop??[])
  const [position,move]=useState(saved&&saved.cursor>=0?saved.cursor:initial)
  const [lastSize,remember]=useState(size)
  if(size!==lastSize){remember(size);set([]);move(initial)}
  const [lo,hi]:Bounds=(size===lastSize?history.at(-1):null)??[0,size-1]
  const cursor=Math.min(hi,Math.max(lo,position))
  const zoomed=lo>0||hi<size-1
  function controls(label:(i:number)=>string,valid?:(a:number,b:number)=>boolean,showDate=false){
    if(size<3)return null
    function button(name:string,range:Bounds){
      return <button type="button" disabled={range[0]>=range[1]||range[0]===lo&&range[1]===hi||!!valid&&!valid(...range)}
        onClick={()=>set([...history.slice(-15),range])}>{name}</button>
    }
    return <div className="plotWindow" role="group" aria-label={zh?'图内缩放':'Chart zoom'}>
      {showDate&&<time>{label(cursor)}</time>}
      {button(zh?'放大':'Zoom',magnify([lo,hi],cursor))}
      {button(zh?'从此期':'From here',[cursor,hi])}
      {button(zh?'至此期':'To here',[lo,cursor])}
      {history.length>0&&<button type="button" onClick={()=>set(history.slice(0,-1))}>{zh?'撤销缩放':'Undo zoom'}</button>}
      {zoomed&&button(zh?'复位':'Reset',[0,size-1])}
      {zoomed&&<span role="status">{label(lo)} – {label(hi)} · {zh?'仅缩放图表，分析样本不变':'Chart only. Analysis sample unchanged.'}</span>}
    </div>
  }
  function slider(title:string,description:string,x:(index:number)=>number,y?:(index:number)=>number){
    function inspect(e:PointerEvent<SVGSVGElement>){
      const matrix=e.currentTarget.getScreenCTM()
      if(matrix){
        const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(matrix.inverse())
        move(nearest(lo,hi,x,p.x,y,p.y))
      }
    }
    function onKeyDown(e:KeyboardEvent<SVGSVGElement>){
      const keys:Record<string,number>={Home:lo,End:hi,ArrowLeft:cursor-1,ArrowRight:cursor+1,ArrowDown:cursor-1,ArrowUp:cursor+1}
      if(!Object.hasOwn(keys,e.key))return
      e.preventDefault()
      move(Math.min(hi,Math.max(lo,keys[e.key])))
    }
    return {'data-inspect':'',role:'slider',tabIndex:0,'aria-label':title,'aria-valuetext':description,
      'aria-valuemin':lo,'aria-valuemax':hi,'aria-valuenow':cursor,onKeyDown,...plotPointers(touch,inspect,()=>move(cursor))}
  }
  return {lo,hi,cursor,move,controls,slider,zoomed}
}

export function Crosshair({x,y,left,right,top,bottom}:{
  x:number,y:number|null,left:number,right:number,top:number,bottom:number
}){
  return <path d={'M'+x+' '+top+'V'+bottom+(y==null?'':'M'+left+' '+y+'H'+right)}
    fill="none" stroke="currentColor" opacity=".65" strokeDasharray="4 4" pointerEvents="none"/>
}
