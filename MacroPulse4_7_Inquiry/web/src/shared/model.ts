const headline = {
  gdp_real_growth: { label: 'Real GDP growth', accent: '#56e6bd', ink: '#098669', tint: '#e0f7ef' },
  cpi_inflation: { label: 'CPI inflation', accent: '#ffae69', ink: '#da681d', tint: '#fff1df' },
  unemployment_rate: { label: 'Unemployment', accent: '#bda5ff', ink: '#8258df', tint: '#f2ecff' },
  policy_rate: { label: 'Policy rate', accent: '#77b7ff', ink: '#3177d6', tint: '#e7f2ff' },
}
export const metrics = {
  ...headline,
  account_ownership_pct: {...headline.gdp_real_growth, label:'Account ownership'},
  digital_payments_made_pct: {...headline.policy_rate, label:'Digital payments'},
  gdp_real_level: {...headline.gdp_real_growth, label:'Real GDP level (constant LCU)'},
  gdp_real_level_usa: {...headline.gdp_real_growth, label:'Real GDP level (US)'},
  health_expenditure_pct_gdp: {...headline.cpi_inflation, label:'Health expenditure'},
  internet_users_pct: {...headline.policy_rate, label:'Internet users'},
  mobile_subscriptions_per100: {...headline.policy_rate, label:'Mobile subscriptions'},
  neet_rate: {...headline.unemployment_rate, label:'NEET rate (youth)'},
  policy_rate_international: {...headline.policy_rate, label:'Policy rate (international)'},
  tertiary_enrollment: {...headline.unemployment_rate, label:'Tertiary enrollment'},
  youth_unemployment_rate: {...headline.unemployment_rate, label:'Youth unemployment'},
}
export const headlineMetric = (key:Metric) => Object.hasOwn(headline,key)
// Use the unrounded difference, including moves displayed as less than 0.01.
export type Direction='up'|'down'|'unchanged'
export function changeDirection(value:number|null|undefined):Direction|undefined {
  if(value==null||!Number.isFinite(value))return undefined
  return value>0?'up':value<0?'down':'unchanged'
}
// These series can cross zero. Counts, shares and unemployment levels remain neutral.
export function readingDirection(metric:Metric,value:number|null) {
  return metric==='gdp_real_growth'||metric==='cpi_inflation'||metric==='policy_rate'||metric==='policy_rate_international'
    ?changeDirection(value):undefined
}
export function suffix(unit:string) {return unit.startsWith('percent')?'%':''}
export function compactValue(value:number, display?:string) {
  if(!display && value!==0 && Math.abs(value)<.01)return String(+value.toPrecision(3))
  return Math.abs(value)>=100000 ? new Intl.NumberFormat('en-US',{notation:'compact',maximumFractionDigits:2}).format(value) : display ?? value.toFixed(2)
}
export type Metric = keyof typeof metrics
export const windows = ['5Y', '10Y', 'All'] as const
export type Span = typeof windows[number]
export type Filter = { country: string, metric: Metric, range: Span }
export type Point = {
  period: string, value: number | null, vintage: string | null,
  evidence_label: string | null, quality_grade: string | null,
  provider: string, code: string, missing_reason: string | null,
  display?: string, change?: Card['change'],
}
type Latest = {
  period: string, value: number, value_display: string, unit: string,
  frequency: string, unit_display: string, source: {system: string, code: string},
  source_label: string, source_url: string | null, vintage: string | null,
  evidence_label: string | null, quality_grade: string | null,
}
export type Card = {
  calendar?:string
  adjustments?:string[],
  indicator_id: Metric, title: string, latest: Latest | null, points: Point[],
  change: null | {
    prior_period: string, prior_value_display: string, change_display: string,
    direction: Direction
  },
  freshness: string, change_reason: string | null, unavailable_reason: string | null,
}
export type Economy = { iso: string, name: string, cards: Card[] }
export type Snapshot = {
  frozen?:boolean,
  economies: Economy[], revision: string | null, retrieved: string, schema: number, batch_id:string, cached:boolean, warning:string
}

// Bind the freshness state as well as the local identifier. A newly stale
// batch requires a visible warning before another page may use it.
export function queryId(s:Snapshot){return (s.cached?'saved.':'')+s.batch_id}

export function readFilter(query: string, economies: Economy[]): Filter {
  const p = new URLSearchParams(query)
  const country = p.get('country')?.toUpperCase()
  const metric = p.get('metric')
  const range = p.get('range')
  return {
    country: economies.find(c => c.iso === country)?.iso ??
      economies.find(c => c.iso === 'USA')?.iso ?? economies[0].iso,
    metric: metric && Object.hasOwn(metrics, metric) ? metric as Metric : 'gdp_real_growth',
    range: windows.find(w => w === range) ?? '10Y',
  }
}

export function resolve(economies: Economy[], filter: Filter) {
  const requested=economies.find(c=>c.iso===filter.country)
  const economy=requested??economies[0]
  const selected = economy.cards.find(c => c.indicator_id === filter.metric)
  const card = selected?.latest ? selected : economy.cards.find(c => c.latest) ?? economy.cards[0]
  return { economy, card, missingCountry:!requested, fallback:!requested || filter.metric !== card.indicator_id }
}

const monthIndex = (date: string) => Number(date.slice(0,4)) * 12 + Number(date.slice(5,7))
export const monthOf = (p: Pick<Point,'period'>) => monthIndex(p.period)
export const provider = (s?: string) => ({ world_bank: 'World Bank', fred: 'FRED', bis: 'BIS', ilostat: 'ILOSTAT' }[s ?? ''] || s || 'Unknown')
export function dateLabel(date: string, freq: string) {
  if(freq==='quarterly')return date.slice(0,4)+' Q'+Math.ceil(Number(date.slice(5,7))/3)
  return freq === 'annual' ? date.slice(0,4) :
    new Date(date).toLocaleDateString('en-US', { month:'short', year:'numeric', timeZone:'UTC' })
}
export function validCalendar(s:unknown,range:Span):s is string{
  if(typeof s!=='string'||!/^\d{4}-\d{4}$/.test(s))return false
  const [from,to]=s.split('-').map(Number)
  return from>=1801&&to<=2200&&to-from+1===parseInt(range)
}
export function series(c: Card, range: Span): Point[] {
  if(c.latest?.frequency==='annual'&&validCalendar(c.calendar,range)){
    const [a,b]=c.calendar.split('-')
    return c.points.filter(p=>p.period.slice(0,4)>=a&&p.period.slice(0,4)<=b)
  }
  if (!c.latest || range === 'All') return c.points
  const start = monthOf(c.latest) - parseInt(range) * 12
  return c.points.filter(p => monthOf(p) >= start)
}

// Competition ranking over the eligible observations. Independent of display order.
export function rankOf(rows:readonly {economy:{iso:string},value:number}[],iso:string){
  const focus=rows.find(row=>row.economy.iso===iso)
  if(!focus||rows.length<2)return null
  return {
    position:1+rows.filter(row=>row.value>focus.value).length,
    tied:rows.some(row=>row!==focus&&row.value===focus.value),
  }
}

export function peers(economies: Economy[], card: Card, period=card.latest?.period) {
  const ref = card.latest
  if (!ref || !period) return []
  if(ref.unit==='constant_local_currency')return []
  return economies.flatMap(economy => {
    const match = economy.cards.find(c => c.indicator_id === card.indicator_id)
    const data = match?.latest
    if (!match || !data || data.unit !== ref.unit || data.frequency !== ref.frequency) return []
    const point = match.points.find(p => p.period === period)
    if (point?.value == null) return []
    const points = match.points.filter(p => p.period <= period)
    const same = period === data.period
    return [{ economy, value: point.value, display: point.display ?? point.value.toFixed(2), card: {
      ...match, points, latest: {...data, period, value:point.value, value_display:point.display??String(point.value)},
      change: same ? match.change : point.change ?? null,
    } }]
  })
}

// A missing row and a skipped period both break the line. Never connect over a gap.
type ValuePoint = Point & {value:number}
export function segments(points: Point[], frequency: string) {
  const groups: ValuePoint[][] = []
  let last: number | undefined
  for (const p of points) {
    if (p.value === null) { last = undefined; continue }
    const t = monthOf(p)
    if (last === undefined || t - last !== (frequency === 'annual' ? 12 : frequency==='quarterly' ? 3 : 1)) groups.push([])
    groups.at(-1)!.push({...p, value:p.value})
    last = t
  }
  return groups
}

export function scale(points: Pick<Point,'value'>[]) {
  const values = points.flatMap(p => p.value == null ? [] : [p.value])
  if (!values.length) return {min:0, max:1, ticks:[0,1]}
  const low = Math.min(...values), high = Math.max(...values)
  const gap = (high - low || Math.max(1, Math.abs(high) * .2)) / 4
  const pow = 10 ** Math.floor(Math.log10(gap))
  const step = [1,1.5,2,2.5,3,4,5,6,8,10].find(x => x * pow >= gap)! * pow
  const min = Math.floor((low - step * .09) / step)
  const max = Math.ceil((high + step * .09) / step)
  const ticks = Array.from({length:max-min+1}, (_,i) => +((min+i)*step).toPrecision(10))
  return {min:ticks[0], max:ticks.at(-1)!, ticks}
}

export function closest(points: Point[], target: number) {
  return points.reduce((idx,p,i) =>
    Math.abs(monthOf(p)-target) < Math.abs(monthOf(points[idx])-target) ? i : idx, 0)
}

export function encodeCsv(snapshot:Snapshot, iso:string, card:Card, range:Span) {
  const source=snapshot.economies.find(e=>e.iso===iso)?.cards.find(c=>c.indicator_id===card.indicator_id)
  // A custom interval can restrict rows, but cannot change their origin.
  const rows=new Set(source?.points)
  if(!source||source.latest!==card.latest||card.points.some(p=>!rows.has(p)))throw new Error('Selection no longer matches the current data.')
  function cell(v: string | number | null | undefined) {
    const text = typeof v === 'string' && /^[=+@\t\r-]/.test(v) ? "'" + v : String(v ?? '')
    return '"' + text.replaceAll('"','""') + '"'
  }
  return [
    ['country','indicator','period','value','unit','frequency','vintage','provider','code','evidence','quality','missing_reason','retrieved_utc','revision','local_batch'],
    ...series(card,range).map(p=>[iso,card.indicator_id,p.period,p.value,card.latest?.unit,card.latest?.frequency,
      p.vintage,p.provider,p.code,p.evidence_label,p.quality_grade,p.missing_reason,snapshot.retrieved,snapshot.revision ?? 'unpinned',snapshot.batch_id])
  ].map(row=>row.map(cell).join(',')).join('\r\n')
}
