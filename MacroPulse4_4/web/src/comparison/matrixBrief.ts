import { amount, context, isLevel, readingText, seriesBrief, subject, unitOf, type Brief, type Describe } from '../shared/seriesBrief.ts'
import type { Metric } from '../shared/model.ts'
import { annualRates, isRate } from '../shared/evidence.ts'
import { deltaValue as diff, isSurvey } from './comparisonModel.ts'
import type { Matrix, Mode } from './comparisonTypes.ts'

type Column={period:string,values:number[]}
const distance=(row:Column)=>diff(Math.max(...row.values),Math.min(...row.values))
const sentence=(s:string)=>s.charAt(0).toUpperCase()+s.slice(1)
const limited=(title:string,text:string,span=''):Brief=>({title,text,span,limited:true})

// Use the actual bar values, including the server's means of twelve observed months.
// A selected historical bar must never be explained using later observations.
function matched(d:Matrix,view:Mode):Column[]{
  const field=view==='Indexed'?'indexed':'value'
  const bars=view==='Common period'
  const selected=bars?d.bars[0]?.period:undefined
  if(bars&&(!selected||d.bars.length!==d.countries.length||d.bars.some((b,i)=>
    b.period!==selected||b.country!==d.countries[i]||!Number.isFinite(b.value))))return []
  const rows:Column[]=[]
  if(!selected||d.frequency!=='monthly'||selected.length!==4){
    if(selected){
      const col=d.periods.indexOf(selected)
      if(col<0||d.bars.some((bar,i)=>bar.value!==d.cells[i][col].value))return []
    }
    for(const [i,period] of d.periods.entries()){
      if(selected&&period>=selected)break
      const values=d.cells.map(row=>row[i][field])
      if(values.every((n):n is number=>n!==null&&Number.isFinite(n)))rows.push({period,values})
    }
  }
  if(selected)rows.push({period:selected,values:d.bars.map(b=>b.value)})
  return rows
}

function snapshotBrief(row:Column,names:string[],metric:Metric,span:string,zh:boolean,mean:boolean,selected:boolean):Brief{
  const gap=distance(row)
  const high=names.filter((_,i)=>row.values[i]===Math.max(...row.values))
  const low=names.filter((_,i)=>row.values[i]===Math.min(...row.values))
  const join=(list:string[])=>list.join(zh?'、':', ')
  // An early bar or a selected annual mean does not imply a single point in the full window.
  const when=zh&&/^\d{4}$/.test(span)?span+' 年':span
  const prefix=selected?when+(zh?'，':' · '):
    zh?'仅 '+when+'可比，':'Only '+when+' overlaps. '
  const size=readingText(gap)+unitOf(metric,zh)
  const pair=names.length===2
  const result=!gap?(zh?'各地读数相同':'All readings were equal'):
    pair?(zh?high[0]+'高 '+size:sentence(high[0])+' was higher by '+size):
      zh?join(high)+(high.length>1?'并列':'')+'最高，'+join(low)+(low.length>1?'并列':'')+'最低':
        sentence(join(high))+' ranked highest, '+join(low)+' lowest'
  const title=prefix+result
  const text=(!pair&&gap?(zh?'两端相差 ':'The spread was ')+size+(zh?'。':'. '):'')+
    (mean?(zh?'各地均取全年 12 个月的平均利率，年内的反向调整可能互相抵消。':'Each annual rate averages all twelve months and can mask moves in opposite directions.'):
      (zh?'缺少更早的共同观测，无法判断差距如何变化。':'No earlier matched observation is available to measure a change in the gap.'))
  return {title,text,span}
}

const surveyLabels:Partial<Record<Metric,[string,string]>>={
  account_ownership_pct:['账户拥有率','Account ownership'],
  digital_payments_made_pct:['数字支付使用率','Digital payment use'],
}
const pairLabels:Partial<Record<Metric,string>>={
  mobile_subscriptions_per100:'每百人订阅数',tertiary_enrollment:'毛入学率',
  health_expenditure_pct_gdp:'卫生支出占比',neet_rate:'青年 NEET 比例',
}

function groupDirection(changes:number[],names:string[],noun:string,zh:boolean){
  const groups=[1,-1,0].flatMap((sign,i)=>{
    const members=names.filter((_,j)=>Math.sign(changes[j])===sign)
    if(!members.length)return []
    const who=members.length>2?members.length+(zh?' 个经济体':' economies'):members.join(zh?'、':' and ')
    const verb=zh?['上升','下降','持平'][i]:['rose','fell','held steady'][i]
    if(members.length===names.length)return [zh?noun+'均'+verb:noun+' '+verb+' everywhere']
    return [zh?who+verb:verb+' in '+who]
  })
  if(groups.length===1||zh)return groups.join('，')
  return noun+' '+groups.slice(0,-1).join(', ')+' and '+groups.at(-1)
}

function groupBrief(a:Column,b:Column,names:string[],metric:Metric,zh:boolean,index:boolean){
  const changes=b.values.map((v,i)=>diff(v,a.values[i]))
  const start=distance(a),end=distance(b)
  const spread=end>start?(zh?'差距扩大':'the spread widened'):
    end<start?(zh?'差距缩小':'the spread narrowed'):(zh?'差距不变':'the spread held steady')
  const sizes=changes.map(Math.abs)
  const max=Math.max(...sizes),largest=sizes.indexOf(max)
  const only=max&&largest===sizes.lastIndexOf(max)
  const noun=index?(zh?'指数':'Index values'):surveyLabels[metric]?.[zh?0:1]??subject(metric,zh)
  const title=groupDirection(changes,names,noun,zh)+(zh?'，'+spread:'. '+sentence(spread))
  const focus=only?(zh?names[largest]+'变动最大，'+(changes[largest]>0?'上升':'下降')+' ':
    sentence(names[largest])+' moved most, '+(changes[largest]>0?'up ':'down '))+amount(max)+unitOf(metric,zh,index)+(zh?'。':'. '):''
  const before=amount(start),after=amount(end)
  const movement=start===end?(zh?'保持在 ':'stayed at ')+after:
    before===after?(zh?'变动不足 ':'changed by less than ')+'0.01':
    (zh?'从 ':'went from ')+before+(zh?' 变为 ':' to ')+after
  const text=focus+(zh?'最大差距':'The spread ')+movement+unitOf(metric,zh,index)+(zh?'。':'.')
  return {title,text}
}

function pairBrief(a:Column,b:Column,names:string[],metric:Metric,zh:boolean){
  const [x,y]=b.values
  const before=diff(a.values[0],a.values[1]),after=diff(x,y)
  const high=names[after>0?0:1],low=names[after>0?1:0]
  const left=diff(x,a.values[0]),right=diff(y,a.values[1])
  const shift=diff(Math.abs(after),Math.abs(before))
  const reversed=before*after<0
  const big=Math.abs(left)>Math.abs(right)?0:1
  const faster=names[big],other=names[1-big]
  const majorMove=big?right:left,otherMove=big?left:right
  const unit=unitOf(metric,zh)

  function headline(){
    const detail=surveyLabels[metric]?.[0]??pairLabels[metric]??subject(metric,zh)
    if(!after){
      if(before)return zh?'两地的'+detail+'不再有差距':'The gap closed'
      return zh?detail+'在起点和终点都持平':'The two were level at both endpoints'
    }
    if(reversed)return zh?high+'的'+detail+'由低于'+low+'转为高于'+low:sentence(high)+' moved from below '+low+' to above it'
    if(!before)return zh?detail+'从持平转为'+high+'更高':'A gap opened up with '+high+' moving higher'
    // A more-than-halved gap takes precedence even if both readings moved together.
    if(shift<0&&Math.abs(after)*2<Math.abs(before))
      return zh?detail+'差距收窄过半，'+high+'仍较高':'The gap more than halved, with '+high+' still higher'
    if(left===right){
      if(left)return zh?'两地'+detail+'同幅变化，差距不变':'Both changed equally, leaving the gap unchanged'
      return zh?'两地'+detail+'均与期初持平':'Both ended where they started'
    }
    const spread=shift!==0&&Math.abs(shift)<.01?(zh?'差距基本不变':'the gap barely changed'):
      shift>0?(zh?'差距扩大':'the gap widened'):shift<0?(zh?'差距缩小':'the gap narrowed'):(zh?'差距持平':'the gap held steady')
    if(!otherMove)return zh?other+'的'+detail+'不变，'+spread:sentence(other)+' held steady and '+spread
    if((left>0)!==(right>0))return zh?detail+'一升一降，'+spread:'The two moved in opposite directions and '+spread
    const direction=left>0?(zh?'升幅更大':' rose faster'):(zh?'降幅更大':' fell faster')
    return zh?faster+'的'+detail+direction+'，'+spread:sentence(faster)+direction+' and '+spread
  }

  function movement(){
    if(left===right)return ''
    const action=(v:number)=>v>0?(zh?'上升 ':'rose by '):(zh?'下降 ':'fell by ')
    const first=action(majorMove)+amount(majorMove)+unit
    const second=otherMove===0?(zh?'持平':'held steady'):action(otherMove)+amount(otherMove)+unit
    return zh?faster+first+'，'+other+second+'。':sentence(faster)+' '+first+', while '+other+' '+second+'. '
  }

  const title=headline()
  const start=amount(Math.abs(before)),end=amount(Math.abs(after))
  const change=shift&&start===end?(zh?'差距变动不足 0.01'+unit+'。':'The gap changed by less than 0.01'+unit+'.'):
    shift?(zh?'差距从 '+start+' 变为 '+end+unit+'。':'The gap went from '+start+' to '+end+unit+'.'):
      (zh?'差距保持在 '+end+unit+'。':'The gap stayed at '+end+unit+'.')
  const level=after&&!reversed&&!title.includes(high)?(zh?'期末'+high+'较高。':sentence(high)+' was higher at the end. '):''
  return {title,text:movement()+level+change}
}

export function matrixBrief(d:Matrix,mode:Mode,metric:Metric,names:string[],date:Describe,zh:boolean):Brief|null{
  const ids=d.countries
  if(d.blocked||!ids.length||ids.length!==names.length||ids.length!==d.cells.length||new Set(ids).size!==ids.length||
    d.cells.some(row=>row.length!==d.periods.length)||d.periods.some((p,i)=>i>0&&p<=d.periods[i-1]))return null
  if(d.cells.some(row=>row.some(cell=>cell.value!=null&&!Number.isFinite(cell.value))))return null
  const index=d.cross_currency||mode==='Indexed',bars=!index&&mode==='Common period'
  if(index&&(!d.eligible||!d.base||!d.bases.includes(d.base)))return null
  if(!index&&isLevel(metric)&&ids.length>1&&d.cells.every(row=>row.some(c=>c.value!=null)))return null
  const sources=new Set(d.cells.flatMap(row=>row.flatMap(c=>c.value==null?[]:[c.source])))
  if(sources.size>1||sources.has(null)||(d.adjustments?.length??0)>1||isRate(metric)&&(annualRates[metric][1]!==d.raw_unit||
    d.frequency!=='annual'||d.cells.some(row=>row.some(c=>c.value!=null&&c.source!=='World Bank '+annualRates[metric][0]))))
    return limited(zh?'当前口径不一致':'The series use different definitions',
      zh?'请先核对单位、来源与季节调整方式。':'Check the units, sources and seasonal adjustment before comparing.')
  const columns=matched(d,index?'Indexed':mode)
  const last=columns.at(-1)
  const raw=d.cells.map(row=>row.flatMap((c,i)=>c.value==null?[]:[{period:d.periods[i],value:c.value}]))
  const present=raw.flatMap((row,i)=>row.length?[i]:[])
  const mean=!!last&&last.period.length===4&&d.frequency==='monthly'
  if(!last){
    if(bars&&d.bars.length)return null
    if(bars&&present.length===ids.length&&d.frequency==='monthly'&&d.cells[0].some((_,i)=>d.cells.every(row=>row[i].value!=null)))
      return limited(zh?'没有所有经济体都记录完整的年份':'No complete year is available for every economy',
        zh?'年均值需要每个经济体都有 12 个月的记录。可取消年均选项，按共同月份查看。':
        'Annual means require all twelve months. Turn off annual means to compare matched months.')
    const missing=names.filter((_,i)=>!raw[i].length)
    const periods=present.map(i=>{
      const row=raw[i]
      const count=zh?'（'+row.length+' 期）':' ('+row.length+(row.length===1?' reading)':' readings)')
      return names[i]+' '+date(row[0].period)+(row.length>1?'–'+date(row.at(-1)!.period):'')+count
    })
    const usOnly=(metric==='policy_rate'||metric==='gdp_real_level_usa')&&ids.some(id=>id!=='USA')
    const title=usOnly?(zh?'该序列仅覆盖美国':'This series covers the US only'):
      missing.length?missing.join(zh?'、':', ')+(zh?'在所选期间没有有效值':' — no observations in this window'):
      zh?'所选经济体没有共同观测期':'The selected economies have no matched period'
    const hint=usOnly?(metric==='policy_rate'?(zh?'跨国对比可改选「政策利率（国际）」。':'For cross-country comparisons choose the international policy rate.'):
      (zh?'跨国对比可改选按共同基期计算的实际 GDP 指数。':'Choose real GDP in constant local currency for a shared-base comparison.')):
      zh?'可核对各地覆盖或改选经济体。':'Check coverage by economy or change the selection.'
    return limited(title,(periods.length?periods.join(' · ')+(zh?'。':'. '):'')+hint)
  }
  const first=columns[0]
  if(ids.length===1&&!index){
    const single=seriesBrief(metric,ids[0],columns.map(c=>({period:c.period,value:c.values[0]})),date,zh)
    if(mean&&single)return {...single,title:zh?'本年只选了一个经济体':'One economy is selected',text:zh?'所选利率取全年十二个月的均值，无法比较经济体之间的差异。':'The annual rate averages twelve months. Select another economy to compare annual means.'}
    return single
  }
  const note=context(metric,zh,ids,mean?last.period+'-01':bars?(columns.at(-2)?.period??last.period):first.period,mean?last.period+'-12':last.period)
  if(index){
    const base=columns.find(c=>c.period===d.base)
    if(!base||base.values.some(v=>v!==100))return null
    const earlier=last===base
    const end=earlier?first:last
    const span=date(base.period)+(end===base?'':' → '+date(end.period))
    if(end===base)return limited(zh?'只有共同基期，无法比较后续变化':'Only the base period is available',
      zh?'基期的指数按定义均为 100，不能据此判断各地规模。':'All base values equal 100 by definition. They cannot rank economic size.',span)
    const movement=end.values.map(v=>diff(v,100))
    const summary=groupBrief(base,end,names,metric,zh,true)
    let title=ids.length===1?subject(metric,zh)+(movement[0]>0?(zh?'高于基期':' was above the base'):movement[0]<0?(zh?'低于基期':' was below the base'):(zh?'与基期持平':' equaled the base')):
      ids.length!==2||movement[0]===movement[1]?summary.title:
        sentence(names[movement[0]>movement[1]?0:1])+(zh?'相对基期的变化率更高':' had the higher percentage change from the base')
    if(ids.length===2&&movement[0]!==movement[1]&&movement.every(v=>v>0)){
      const higher=names[movement[0]>movement[1]?0:1]
      title=zh?'两地'+subject(metric,zh)+(isLevel(metric)?' 均':'均')+'高于基期，'+higher+'相对增幅更大':
        'Both exceeded their base levels, with a larger relative increase in '+higher
    }
    const text=ids.length>2?summary.text:names.map((name,i)=>(i?name:sentence(name))+(movement[i]===0?(zh?'与基期持平':' was at its base'):
      (movement[i]>0?(zh?'比基期高 ':' was above its base by '):(zh?'比基期低 ':' was below its base by '))+amount(movement[i])+'%')).join(zh?'，':', while ')+(zh?'。':'.')
    return {title,text,span,note:(earlier?(zh?'基期在期末，这里回看更早的共同期。':'The base is the last period. The comparison looks back. '):'')+
      (isLevel(metric)?(zh?'各地按本币不变价计算，只能比较实际产出相对各自基期的变化，无法判断经济体量大小。':'Each economy uses its own currency at constant prices. Index values cannot rank economic size.'):
        (zh?'指数以各自基期为 100，反映相对变化，不能据此比较原始水平。':'Each index starts at 100. It compares relative changes and cannot rank original levels.'))}
  }
  if(isLevel(metric))return null
  if(last===first)return {...snapshotBrief(last,names,metric,date(last.period),zh,mean,bars&&(mean||d.common?.length!==1)),note}
  const start=bars?columns.at(-2)!:first
  const span=date(start.period)+' – '+date(last.period)
  const basic=ids.length===2?pairBrief(start,last,names,metric,zh):groupBrief(start,last,names,metric,zh,false)
  const gap=!bars&&last.period<d.periods.at(-1)!?(zh?'最近共同期为 '+date(last.period)+'。':'Last matched observation in '+date(last.period)+'. '):''
  const timing=isSurvey(metric)&&!bars?(zh?'按共同调查年份比较。':'Matched survey years only. '):''
  const prior=columns.at(-2)!
  const net=diff(distance(last),distance(start))
  const recent=diff(distance(last),distance(prior))
  if(!bars&&ids.length===2&&net*recent<0&&Math.abs(recent)>=.01){
    const turn=zh?'不过，与 '+date(prior.period)+' 相比，差距反而'+(recent<0?'缩小。':'扩大。'):
      ' Since '+date(prior.period)+', however, the gap '+(recent<0?'narrowed':'widened')+'.'
    basic.text+=turn
  }
  let meaning=note
  if(metric==='gdp_real_growth'||metric==='cpi_inflation'){
    const positive=last.values.every(v=>v>0)
    const end=date(last.period)
    meaning=!positive?note:metric==='gdp_real_growth'?
      (zh?end+' 年各地实际产出都高于上年。':'Output rose year over year in every selected economy in '+end+'.'):
      (zh?end+' 年各地平均物价都高于上年。':'Average prices rose year over year in every selected economy in '+end+'.')
  }
  if(isSurvey(metric)&&mode==='Trend'&&ids.length>2){
    return {...basic,span:(zh?'共同调查年 ':'Matched surveys ')+span}
  }
  return {...basic,span,note:gap+timing+meaning}
}
