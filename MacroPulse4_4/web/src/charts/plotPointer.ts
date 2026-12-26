import type {PointerEvent} from 'react'

// Native pan-y owns vertical gestures. A horizontal preview is reversible until
// the finger lifts. Touch clicks follow pointerup and must not select after a drag.
export type PlotTouch='drag'|{
  id:number,x:number,y:number,mode:'pending'|'inspect'|'scroll',undo:()=>void
}
export function plotPointers<T extends Element>(touch:{current:PlotTouch|null},
  preview:(event:PointerEvent<T>)=>void,undo:()=>void){
  function inspect(e:PointerEvent<T>,end=false){
    const t=touch.current
    if(!t||t==='drag'||t.id!==e.pointerId)return
    const dx=Math.abs(e.clientX-t.x),dy=Math.abs(e.clientY-t.y)
    if(t.mode==='pending'&&Math.max(dx,dy)>=6)t.mode=dx>1.25*dy?'inspect':'scroll'
    if(t.mode==='inspect'||end&&t.mode==='pending')preview(e)
    if(end)touch.current=t.mode==='pending'?null:'drag'
  }
  return {
    onPointerDown(e:PointerEvent<T>){
      if(e.pointerType!=='touch'){touch.current=null;preview(e);return}
      if(e.isPrimary)touch.current={id:e.pointerId,x:e.clientX,y:e.clientY,mode:'pending',undo}
    },
    onPointerMove(e:PointerEvent<T>){
      if(e.pointerType==='touch')inspect(e)
      else preview(e)
    },
    onPointerUp(e:PointerEvent<T>){
      if(e.pointerType==='touch')inspect(e,true)
    },
    onPointerCancel(e:PointerEvent<T>){
      const t=touch.current
      if(!t||t==='drag'||t.id!==e.pointerId)return
      if(t.mode==='inspect')t.undo()
      touch.current=null
    }
  }
}
