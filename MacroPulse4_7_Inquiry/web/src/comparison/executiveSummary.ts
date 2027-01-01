import {annualHeadline,rankFlips} from './annualHeadline.ts'
import type { RateEvidence } from '../research/annualGap.ts'
import { interpretRate } from '../research/rateInterpretation.ts'
import { researchNumber } from '../research/researchFormat.ts'

type Reading=ReturnType<typeof interpretRate>
type Subject={hi:string,lo:string,measure:string,zh:boolean,names:string[]}
const englishName=(name:string)=>['United States','United Kingdom'].includes(name)?'the '+name:name
const start=(s:string)=>s[0].toUpperCase()+s.slice(1)

function perspective(e:RateEvidence,s:Subject,context:Reading['context']){
  const {hi,lo,zh,measure,names}=s
  const {total,latest,move}=e
  switch(context.kind){
    case 'sensitive':{
      const common=context.majority===null?'':names[context.majority]
      if(total.gap===0)return zh?
        '两国均值相同，逐年高低却有互换。去掉不同年份会改变均值排序。':
        'The two averages are equal, but each country had the higher rate in some years. The ranking depends on which year is omitted.'
      const flips=rankFlips(e).length
      return zh?(common?common+'在多数年份更高。':'')+(flips?'去掉不同年份，均值排名可能反转。':
        '逐年剔除后，原始均差有正有负，按当前精度无法确认排名反转。'):
        (common?start(common)+' had the higher rate most years. ':'')+(flips?'Omitting one year can reverse the ranking.':
          'Omitting one year can change the raw sign, with no clear reversal at this precision.')
    }
    case 'tiePossible':
      return zh?'少算其中一年，两国的平均值就可能持平。':'Leaving out a single year can bring the two averages to a tie.'
    case 'early':{
      const period=total.first+' 至 '+context.through+' 年'
      const contrast=move?.delta&&(move.delta>0)===context.smaller
      const multiple=latest.year!==context.from
      const span=multiple?context.from+' 至 '+latest.year:latest.year
      const recent=multiple?context.from+'–'+latest.year:latest.year
      const comparison=context.smaller?'小于':'大于'
      if(contrast&&multiple)return zh?
        (context.smaller?'两国的'+measure+'仍比早年更接近。':'两国的'+measure+'差距仍比早年更大。')+
        span+' 年间的'+(context.smaller?'最大':'最小')+'差距，也'+comparison+' '+period+'间的'+(context.smaller?'最小':'最大')+'差距。':
        'Even the '+(context.smaller?'widest':'narrowest')+' gap in '+recent+' was '+(context.smaller?'smaller':'larger')+
        ' than every gap in '+total.first+'–'+context.through+'.'
      return zh?'从 '+total.first+' 年到 '+latest.year+' 年，'+hi+'的'+measure+'始终高于'+lo+'。'+
        span+' 年的差距'+(multiple?'都':'')+(contrast?'仍':'')+comparison+' '+period+'间的任何一年。':
        start(hi)+' had the higher rate throughout. The gap in '+recent+' was '+(contrast?'still ':'')+
        (context.smaller?'smaller':'larger')+' than in any year from '+total.first+' to '+context.through+'.'
    }
    case 'run':
      return zh?'从 '+context.from+' 年到 '+latest.year+' 年，'+hi+'的'+measure+'每年都高于'+lo+'。':
        start(hi)+' had the higher rate every year from '+context.from+' to '+latest.year+'.'
    case 'mixed':
      if(context.both&&context.majority!==null){
        const usual=names[context.majority]
        return zh?'从整个时期看，'+usual+'的'+measure+'在多数年份更高，但也有低于对方的年份。':
          start(usual)+' had the higher rate in most years, although the order has varied.'
      }
      if(context.both)return zh?'两国都曾有过更高的'+measure+'，没有哪一方在过半的年份中更高。':
        'Each country had the higher rate at some point, but neither did in a majority of the matched years.'
      return ''
    case 'short':
      return move?(zh?'只有两个可比年份，还无法判断这种变化能否持续。':'Two shared years are too few to establish a trend.'):''
  }
}

function lead(e:RateEvidence,s:Subject,f:Reading){
  const {zh,hi,lo,measure}=s
  const {latest,move,streak}=e
  const when=zh?latest.year+' 年，':'In '+latest.year+', '
  const growth=e.metric==='gdp_real_growth',prices=e.metric==='cpi_inflation'
  const gap=move&&move.delta!==0?(zh?(move.delta>0?'扩大':'缩小'):(move.delta>0?'widened':'narrowed')):(zh?'保持不变':'was unchanged')
  const duration=streak&&streak.steps>=2?(zh?'连续 '+streak.steps+' 年':' for '+streak.steps+' consecutive years'):''
  const spread=zh?'两国差距'+duration+gap:'the gap '+gap+duration
  if(f.kind==='level'){
    const amount=researchNumber(latest.distance,3)
    const title=latest.gap===0?(zh?'两国'+measure+'持平':'The two rates matched'):
      (zh?hi+'的'+measure+'比'+lo+'高 '+amount+' 个百分点':start(hi)+' was '+amount+' pp above '+lo)
    const text=e.total.n===1?(zh?'只有 '+latest.year+' 年两国都有数据，可以比较当年的高低，无法判断差距如何变化。':
      'Only '+latest.year+' has readings for both countries. A change in the gap cannot be measured.'):
      (zh?latest.year+' 年的上一年缺少共同数据，无法判断两国的差距比上年扩大还是缩小。':
      'The year before '+latest.year+' lacks a matched reading, so the annual change in the gap is unknown.')
    if(e.total.n===1)return {title:zh?'仅 '+latest.year+' 年可比，'+title:'Only '+latest.year+' overlaps. '+title,text}
    return {title:latest.year+' · '+title,text}
  }
  if(f.kind==='slowdown'){
    const rate=Number(researchNumber(f.highRate,1))+'%'
    const length=f.falling===2?(zh?'连续第二年':' for a second year'):
      f.falling>2?(zh?'连续 '+f.falling+' 年':' for '+f.falling+' consecutive years'):''
    return zh?{
      title:hi+'的增速优势扩大，主要因为'+lo+'增长放缓',
      text:when+hi+'经济延续了上年约 '+rate+' 的增速。'+lo+'经济仍在增长，但增速'+length+'回落。'+(duration?'两国增速差距'+duration+'扩大。':''),
    }:{
      title:start(hi)+' pulled further ahead as growth slowed in '+lo,
      text:when+hi+' sustained growth of about '+rate+'. Growth in '+lo+' stayed positive but slowed'+length+'.'+(duration?' The gap widened'+duration+'.':''),
    }
  }
  const direction=(n:number)=>zh?(n>0?'上升':n<0?'下降':'持平'):(n>0?'rose':n<0?'fell':'held steady')
  const movements=zh?hi+'的'+measure+direction(f.highChange)+'，'+lo+'的'+measure+direction(f.lowChange):
    'the rate in '+hi+' '+direction(f.highChange)+' and the rate in '+lo+' '+direction(f.lowChange)
  if(f.kind==='cross'&&move){
    const change=move.delta?researchNumber(Math.abs(move.delta)):''
    const distance=researchNumber(latest.distance), prior=researchNumber(move.before.distance)
    return zh?{
      title:hi+'的'+measure+'超过'+lo+'，'+spread,
      text:when+movements+'。'+hi+'高出 '+distance+' 个百分点，上年则是'+lo+'高出 '+prior+' 个百分点。'+
        (change?'两国差距比上年'+gap+' '+change+' 个百分点。':''),
    }:{
      title:start(hi)+' moved above '+lo+' in '+measure,
      text:when+movements+'. '+start(hi)+' was '+distance+' pp higher after '+lo+' was '+prior+' pp higher in '+move.before.year+
        '. The gap '+gap+duration+(change?', by '+change+' pp in '+latest.year:'')+'.',
    }
  }
  if(f.kind==='equal')return zh?{
    title:move?.before.gap?hi+'与'+lo+'的'+measure+'差距消失':'两国'+measure+'继续持平',
    text:when+movements+'，两国最终处在同一水平。',
  }:{
    title:move?.before.gap?'The two rates converged':'The two rates remained equal',
    text:when+movements+'. Both ended at the same level.',
  }
  if(f.kind==='parallel')return zh?{
    title:'两国'+measure+'差距保持不变',
    text:when+hi+'的'+measure+'仍较高。'+(f.highChange?'两国'+measure+direction(f.highChange)+'的幅度相同。':'两国读数都与上年相同。'),
  }:{
    title:'The gap held steady',
    text:when+hi+' still had the higher rate. '+(f.highChange?'Both rates '+direction(f.highChange)+' by the same amount.':'Neither rate changed.'),
  }
  if(f.kind==='converging'){
    const rise=f.highChange>0
    const faster=rise?lo:hi
    const reason=zh?faster+'的'+measure+(rise?'上升':'回落')+'更快':measure+' '+direction(f.highChange)+' faster in '+faster
    const labor=!growth&&!prices
    const meaning=growth?(zh?'两国的经济增速都在'+(rise?'上升':'回落'):'growth rates '+direction(f.highChange)+' in both economies'):
      prices&&f.lowRate>0?(zh?'两国物价都在上涨，涨幅'+(rise?'有所扩大':'有所回落'):'prices rose in both economies, '+(rise?'at a faster pace':'at a slower pace')):
      (zh?'两国的'+measure+'都在'+direction(f.highChange):measure+' '+direction(f.highChange)+' in both countries')
    return zh?{
      title:labor&&rise?measure+'都高于上年，差距缩小':prices&&!rise&&f.lowRate>0?'两国通胀同步降温，物价仍在上涨':reason+'，'+spread,
      text:when+(labor&&rise?hi+'的'+measure+'仍高于'+lo+'。'+lo+'升幅更大，'+spread+'。':
        prices&&!rise&&f.lowRate>0?reason+'，'+spread+'。':meaning+'。'+hi+'的'+measure+'仍高于'+lo+'。'),
    }:{
      title:labor&&rise?start(measure)+' rose in both countries as the gap narrowed':start(reason)+', narrowing the gap',
      text:when+(labor&&rise?reason:meaning)+'. '+(prices&&!rise&&f.lowRate>0?'Consumers still paid more on average for the same basket of goods and services.':
        start(hi)+' still had the higher rate.')+(duration?' The gap narrowed'+duration+'.':''),
    }
  }
  const joint=move?.together
  const bigger=s.names[f.bigger]
  const why=joint?(zh?'两国的'+measure+'都在'+direction(f.highChange)+'，其中'+bigger+'的变化更大':
    measure+' '+direction(f.highChange)+' in both countries, with a larger move in '+bigger):movements
  return zh?{
    title:f.kind==='separate'?'两国'+measure+'从持平转为'+hi+'更高':hi+'的'+measure+'仍较高，'+spread,
    text:when+why+'。'
  }:{
    title:f.kind==='separate'?start(hi)+' moved above '+lo+' after a tie':start(hi)+' kept the higher rate as '+spread,
    text:when+why+'.'
  }
}

export function executiveSummary(e:RateEvidence,names:string[],label:string,zh:boolean){
  const f=interpretRate(e)
  const named=(i:number)=>zh?names[i]:englishName(names[i])
  const measure=zh?(e.metric==='gdp_real_growth'?'经济增速':e.metric==='cpi_inflation'?'通胀率':label):label.replace(/^[A-Z][a-z]/,s=>s.toLowerCase())
  if(e.intent)return annualHeadline(e,names,measure,zh)
  const subject={hi:named(f.high),lo:named(f.low),measure,zh,names:[named(0),named(1)]}
  return {...lead(e,subject,f),perspective:perspective(e,subject,f.context)}
}
