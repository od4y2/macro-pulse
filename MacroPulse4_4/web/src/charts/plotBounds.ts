// Both endpoints address the original sample, including explicit missing rows.
// A view is a crop only. It must never rebase a series or rerun an estimate.
export type Bounds = [number,number]
export function magnify([lo,hi]:Bounds,cursor:number):Bounds {
  const span=Math.ceil((hi-lo)/2)
  const start=Math.max(lo,Math.min(hi-span,cursor-Math.floor(span/2)))
  return [start,start+span]
}

export function nearest(lo:number,hi:number,x:(i:number)=>number,target:number,y?:(i:number)=>number,level=0){
  const distance=(i:number)=>Math.hypot(x(i)-target,y?y(i)-level:0)
  let best=lo
  for(let i=lo+1;i<=hi;i++)if(distance(i)<distance(best))best=i
  return best
}
