import {researchNumber as num} from '../research/researchFormat.ts'
import type {AnnualQuestion} from '../research/annualQuestion.ts'
import {summarizeYears,type RateEvidence} from '../research/annualGap.ts'

export function meanRank(t:RateEvidence['total']){
  return !t.gap||Math.abs(t.gap)<.005||num(t.a)===num(t.b)?0:Math.sign(t.gap)
}

// This is the same choice used by the visible heading and by frozen reports.
type Facts=Pick<RateEvidence,'total'|'rows'|'run'|'per100'> & AnnualQuestion

// Saved evidence includes every raw sign change. A visible reversal must
// also survive the same near-tie test used by the actual trial.
export function rankFlips({total,rows,omit,per100}:Facts){
  const sign=meanRank(total)
  if(omit||per100||!sign||rows.length<3)return []
  return rows.filter(row=>sign*meanRank(summarizeYears(rows.filter(r=>r!==row))!)<0).map(r=>r.year)
}
export function annualCounts(t:Facts['total'],[a,b]:string[],zh:boolean){
  const years=(n:number)=>n+(n===1?' year':' years')
  return zh?a+'较高 '+t.higher+' 年，'+b+'较高 '+t.lower+' 年，持平 '+t.tied+' 年':
    a+' higher in '+years(t.higher)+', '+b+' in '+years(t.lower)+', '+t.tied+(t.tied===1?' tie':' ties')
}
export function annualHeadline(e:Facts,names:string[],metric:string,zh:boolean){
  const {total:t,rows,run}=e
  const first=rows[0],last=rows.at(-1)!
  const primary=t.n===1?'last':e.intent??'mean'
  const [a,b]=names
  const unit=e.per100?(zh?' 个/百人':' per 100'):'%'
  const pp=e.per100?unit:(zh?' 个百分点':' pp')
  const n=(x:number)=>num(x)+unit
  const near=(x:number,y:number)=>n(x)===n(y)||Math.abs(x-y)<.005
  const compare=(x:number,y:number)=>x===y?(zh?'持平':'Tied'):near(x,y)?(zh?'按当前精度近似持平':'nearly tied at this precision'):
    zh?names[Number(x<y)]+'更高':names[Number(x<y)]+' higher'
  const values=(x:number,y:number)=>a+' '+n(x)+(zh?'，':', ')+b+' '+n(y)
  const years=t.first+'–'+t.last
  const level=t.last+' · '+metric+' · '+values(last.a,last.b)+' · '+compare(last.a,last.b)
  const counts=annualCounts(t,names,zh)
  if(primary==='last')return {primary,title:level,text:t.n===1?
    (zh?'仅该年可比，无法判定趋势或回答跨年目标。':'Only this year is shared. No trend or multi-year conclusion is possible.'):
    (zh?'末年只比较最近的共同观测。绝对差距为':'Last matched year. Absolute gap')+' '+num(last.distance,3)+pp}
  const scope=years+' · '+metric+' · '
  if(primary==='count')return {primary,title:scope+counts,text:t.n+(zh?' 个共同年，按未舍入数值逐年比较。':' shared years, compared before rounding.')}
  if(primary==='distance'){
    const delta=last.distance-first.distance
    return {primary,title:scope+a+' / '+b+' '+(zh?'绝对差距':'Absolute gap')+' '+num(first.distance,3)+' → '+num(last.distance,3)+pp,
      text:(zh?'首末共同年相差幅度的变化 ':'Change between matched endpoints ')+(delta>0?'+':'')+num(delta,3)+pp+
        ' · '+a+' − '+b+' '+num(first.gap,3)+' → '+num(last.gap,3)+pp+(t.n<+t.last-+t.first+1?(zh?' · 中间有缺口，仅看首末差':' · Gaps interrupt the series. Endpoints only.'):'')}
  }
  if(primary==='trend'){
    const change=a+' '+n(first.a)+' → '+n(last.a)+' · '+b+' '+n(first.b)+' → '+n(last.b)
    const segment=(x:string,y:string,sign:number)=>(x===y?x:x+'–'+y)+' '+names[Number(sign<0)]+
      (x===y?(zh?'更高':' higher'):(zh?'每年更高':' higher each year'))
    const early=run?rows.filter(r=>r.year<run.first):[]
    const continuous=rows.length===+t.last- +t.first+1
    const switched=run&&continuous&&early.length>0&&early.every(r=>r.gap*run.gap<0)
    const lead=switched?segment(first.year,early.at(-1)!.year,first.gap)+(zh?'，':', ')+segment(run.first,t.last,run.gap):change
    return {primary,title:scope+lead,text:(switched?change:counts)+' · '+(zh?
      (continuous?'起止变化不代表逐年同向。':'缺年断开，只比较有效观测。'):
      (continuous?'Endpoint changes need not be monotonic.':'Missing years interrupt the trend.'))}
  }
  const gap=t.gap
  const flip=!e.ten&&rankFlips(e)[0]
  return {primary,title:(zh?years+' 年均'+metric+' · ':scope+'Mean · ')+values(t.a,t.b)+' · '+(!gap?(zh?'持平':'Tied'):compare(t.a,t.b)),
    text:a+' − '+b+' ≈ '+(gap>0?'+':'')+num(gap,5)+pp+' · '+t.n+(zh?' 个共同年等权。':' equally weighted shared years. ')+
    (gap*last.gap<0?(zh?'末年顺序相反。':'The final-year order differs. ')+level:''),
    perspective:flip?(zh?'仅去掉 '+flip+' 年，均值排序就会反转。':'Omitting '+flip+' alone reverses the mean ranking.'):counts}
}
