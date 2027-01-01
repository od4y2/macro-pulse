// Hints may start public reads but never choose the page's filters.
// Recreate only known API fields. Never forward arbitrary query text.
{
  // Keep the deadline through response headers, handoff and body parsing.
  // This script runs before the main bundle and cannot import its modules.
  function prefetch(path, batch) {
    const controller = new AbortController()
    const timeout = 45000
    const deadline = performance.now() + timeout
    const timer = setTimeout(() => {
      if (window.mpJob?.controller === controller) delete window.mpJob
      controller.abort()
    }, timeout)
    const headers = batch ? {'X-MacroPulse-Batch':batch} : {}
    if (batch && path.startsWith('/api/labor?') && !batch.startsWith('saved.')) {
      const local = ['127.0.0.1','localhost','[::1]'].includes(location.hostname)
      headers['X-MacroPulse-Jobs'] = local ? 'adjacent' : 'history'
    }
    const pending = fetch(path, {headers, cache:'no-store', referrerPolicy:'no-referrer', signal:controller.signal})
      .catch(() => null)
    return {path, batch, controller, pending, timer, deadline}
  }
  // These are the same imports as the first-page hints in app/views.ts.
  // Only use the build's own files. Older browsers keep the normal import.
  function preloadPage(params) {
    if (typeof document === 'undefined' || params.has('daily') || params.has('demo')) return
    const story = !params.size || params.has('story') && !params.has('plan')
    if (!story && params.getAll('page').length !== 1) return
    const page = params.get('page')
    const files = document.currentScript?.dataset
    const compare = (page === 'comparison' || page === 'country') && !params.has('plan')
    const guide = page === 'research' && params.get('guide') === '1' && params.getAll('guide').length === 1
    const list = story ? files?.story : compare ? files?.compare : guide ? files?.guide : ''
    if (!list) return
    // The factor editor is loaded by the guide. Start its public module now,
    // without issuing a data query or reading any private editor state.
    const extra = guide && params.get('factors') === '1' ? files?.factors : ''
    for (const href of new Set((list + ' ' + (extra || '')).split(' '))) {
      if (!/^\/assets\/[\w.-]+\.js$/.test(href)) continue
      const link = document.createElement('link')
      if (!link.relList?.supports?.('modulepreload')) return
      link.rel = 'modulepreload'
      link.as = 'script'
      link.crossOrigin = ''
      link.referrerPolicy = 'no-referrer'
      link.href = href
      document.head.appendChild(link)
    }
  }

  function studyPath(params, metric, pinned) {
    const known = ['BRA','CHN','DEU','GBR','IND','JPN','KOR','MEX','USA','ZAF']
    if (!search) {
      try {
        const saved = sessionStorage.getItem('macropulse.lastStory.v1')
        const hit = saved?.match(/^\?story=jobs&country=([A-Z]{3})&year=(\d{4})(?:(&follow=1)|&jobEnd=(\d{4})(?:&jobFollow=1)?)?$/)
        if (hit && (!hit[4] || +hit[4]>+hit[2] && +hit[4]-hit[2]<10 && +hit[4]<=2200) && known.includes(hit[1]) && +hit[2]>=1801 && +hit[2]<=2200) {
          // The catalog must confirm a locked year beyond the original archive.
          if (!hit[3] && +hit[2]>2025) return
          params = new URLSearchParams({country:hit[1]})
          if (!hit[3]) params.set('year',hit[2])
        }
      } catch { /* A blocked tab store has no return target. */ }
    }
    const country = params.get('country') ?? 'CHN'
    if (!known.includes(country)) return
    // Only a complete public factor study in the frozen local workspace.
    // Archives, write-first links and extra fields stay with the page.
    if (pinned && params.size===6 && params.get('page')==='research' &&
        params.get('guide')==='1' && params.get('factors')==='1' && params.has('country')) {
      const start=params.get('start'),end=params.get('end')
      if ([start,end].every(y=>/^\d{4}$/.test(y)&&+y>=1801&&+y<=2200) && +end>=+start && +end-+start<100)
        return '/api/research?'+new URLSearchParams({factors:'1',country,start,end})
    }
    if (!search || params.get('story') === 'jobs') {
      if (![...params.keys()].every(k=>['story','country','year','jobEnd','jobFollow','home'].includes(k) && params.getAll(k).length === 1)) return
      const year = params.get('year')
      if (year !== null && (!/^\d{4}$/.test(year) || +year < 1801 || +year > 2200)) return
      return '/api/labor?' + new URLSearchParams({country,year:year??'latest'})
    }
    // Require the full pair and range. Missing values can come from tab
    // storage, and calendar dates, groups and basis options need the catalog.
    if(params.get('page')==='comparison'&&params.has('mp_v')){
      const fields=['page','country','peer','metric','cmp_from','cmp_through','mp_v','mp_goal','mp_time']
      const peer=params.get('peer'),cmp_from=params.get('cmp_from'),cmp_through=params.get('cmp_through')
      if(params.size!==fields.length||!fields.every(k=>params.has(k))||params.get('mp_v')!=='1'||
        !['calendar','fixed'].includes(params.get('mp_time'))||!['mean','trend','count','distance','last'].includes(params.get('mp_goal'))||
        !['unemployment_rate','cpi_inflation','gdp_real_growth','youth_unemployment_rate'].includes(metric)||
        !known.includes(peer)||peer===country||![cmp_from,cmp_through].every(x=>/^\d{4}$/.test(x)&&+x>=1801&&+x<=2200)||cmp_from>cmp_through)return
      return '/api/comparison?'+new URLSearchParams({country,metric,countries:country+','+peer,annual:'0',cmp_from,cmp_through})
    }
    const fields = ['page','country','peer','metric','range']
    if (params.get('page') !== 'comparison' || params.size !== fields.length ||
        !fields.every(k=>params.has(k))) return
    const peer = params.get('peer'), range = params.get('range')
    if (!known.includes(peer) || peer === country || !['5Y','10Y','All'].includes(range)) return
    return '/api/comparison?' + new URLSearchParams({country,metric,range,countries:country+','+peer,annual:'0'})
  }

  const search = location.search
  const params = new URLSearchParams(search)
  const metrics = params.getAll('metric')
  let prior = false
  try { prior = !!sessionStorage.getItem('macropulse.explore.v1') } catch { prior = true }
  const metric = params.get('story')==='rates'?'policy_rate_international':metrics.length ? metrics[0] :
    (!search || ['home','jobs','prices','growth'].includes(params.get('story')) || !prior) ? 'gdp_real_growth' : ''
  const indicators = ['gdp_real_growth','unemployment_rate','cpi_inflation','policy_rate','policy_rate_international',
    'account_ownership_pct','digital_payments_made_pct','gdp_real_level','gdp_real_level_usa',
    'health_expenditure_pct_gdp','internet_users_pct','mobile_subscriptions_per100','neet_rate',
    'tertiary_enrollment','youth_unemployment_rate']
  if (!params.has('demo') && metrics.length <= 1 && indicators.includes(metric)) {
    const path = '/api/overview?metric=' + metric
    const first = window.mpOverview = prefetch(path)
    // A local immutable build can start a fully specified chart alongside the
    // catalogue. The server and the consuming query both check this batch.
    const pin = typeof document !== 'undefined' && document.currentScript?.dataset?.batch
    const pinned = ['127.0.0.1','localhost','[::1]'].includes(location.hostname) && /^[a-f0-9]{64}$/.test(pin)
    const study = !location.hash && studyPath(params,metric,pinned)
    // Begin decoding only the same frozen public catalogue. The main
    // reader owns the promise and keeps its original path and deadline.
    if(pin&&['127.0.0.1','localhost','[::1]'].includes(location.hostname))first.pending.then(r=>{
      if(r?.ok&&r.headers.get('X-MacroPulse-Batch')===pin&&window.mpOverview===first&&
          !first.body&&location.search===search&&!first.controller.signal.aborted){
        first.early=r.json()
        first.early.catch(()=>{})
      }
    })
    if (study) (pinned ? Promise.resolve() : first.pending).then(response => {
      const batch = pinned ? pin : response?.ok && response.headers.get('X-MacroPulse-Batch')
      if (window.mpOverview !== first || window.mpJob ||
          first.controller.signal.aborted || performance.now() >= first.deadline ||
          location.search !== search || location.hash) return
      // The overview owner handles the body. Never consume or clone it here.
      if (!/^(saved[.])?[a-f0-9]{64}$/.test(batch || '')) return
      if (!search && (localStorage.getItem('macropulse.start.v3') === 'research' ||
          localStorage.getItem('mp4.continue'))) return
      window.mpJob = prefetch(study, batch)
    }).catch(()=>{})
  }
  preloadPage(params)
}
