import { useLanguage } from '../shared/Language.tsx'
import { useQuery } from '../shared/api.ts'
import { referenceReport, changeSincePrior, type Earlier } from './researchReference.ts'
import { subjects } from './researchSubjects.ts'
import { guideHref } from './guideRoute.ts'

const series=['revenue','taxShare','debt','exports','imports','population','births','fertility','perCapita'] as const
const units={
  local:['本币，现价','current local currency'],share:['% GDP','% GDP'],growth:['% / 年','% per year'],
  perThousand:['‰','‰'],children:['每名女性生育数','births per woman'],people:['人','people'],
  usd:['不变价美元','constant USD'],millionYen:['百万日元','million yen']
}

export function Supplement({country,day,year,batch}:{country:string,day:string,year:string,batch:string}){
  const archive=useQuery<Earlier>(!day&&(!year||+year<=2010)?'/api/supplement?kind=history&country='+country:null,batch)
  const {zh}=useLanguage()
  const i=zh?0:1
  const extra=country==='JPN'?(['incomeTax','corporateTax','consumptionTax'] as const):[]
  return <section className="supplement">
    <h3>{zh?'财政、贸易与人口 · 年度补充表':'Fiscal, trade and population · Annual supplement'}</h3>
    <p>{zh?'世界银行 WDI。':'World Bank WDI. '}
      {country==='CHN'&&(zh?'中国进出口量增速使用 IMF 估算。':'China trade volumes use IMF estimates. ')}
      {country==='JPN'&&(zh?'日本税收总额使用财务省一般会计决算。':'Japan tax receipts use Ministry of Finance settlements. ')}
      {zh?'资料更新日不代表单条观测的发布日期。本币金额不跨国相减。':
        'Table update dates are not release dates. Do not subtract amounts in different currencies.'}</p>
    {archive.error&&<p role="alert">{zh?'未能读取 2010 年前的历史数据。':'Pre-2010 data unavailable.'}</p>}
    {archive.loading?<p role="status">{zh?'读取早期年表…':'Loading earlier data…'}</p>:day?<p role="status">{zh?'补充表缺少逐条发布与首次归档时间，已从历史结果排除。':'Excluded from historical results. Row-level release and first collection times are unverified.'}</p>:
      [...series,...extra].map(subject=>{
        const plan={topic:'reference' as const,subject,window:'annual' as const,country,period:year?{from:year,through:year}:undefined}
        const data=referenceReport(plan,archive.data??undefined)
        const latest=data?.rows[0]
        const change=latest&&data&&changeSincePrior(latest,data.unit)
        if(!data||!latest)return <p key={subject}>{subjects[subject][i]} · {zh?'未覆盖':'No coverage'}</p>
        return <a href={guideHref(plan)} key={subject}>
          <b>{subjects[subject][i]}</b> · {data.source==='MOF'?'FY ':''}{latest.year} · {latest.value} {units[data.unit][i]} ↗
          <small>{zh?'较上年':'vs prior year'} · {change?Number(change.value.toPrecision(6))+(change.unit==='pp'?(zh?' 个百分点':' pp'):'%'):'—'}</small>
          <small>{data.source} · {data.version} · {data.rows.at(-1)!.year}–{latest.year} · n={data.rows.length}</small>
        </a>
      })}
  </section>
}
