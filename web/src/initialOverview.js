// Start only an unambiguous, read-only overview while the main bundle loads.
// All other routes use the regular filter resolver. Never send URL text.
{
  const params = new URLSearchParams(location.search)
  const metrics = params.getAll('metric')
  let prior = false
  try { prior = !!sessionStorage.getItem('macropulse.explore.v1') } catch { prior = true }
  const metric = metrics.length ? metrics[0] :
    (!location.search || params.get('story') === 'jobs' || !prior) ? 'gdp_real_growth' : ''
  if (!params.has('demo') && metrics.length <= 1 &&
      ['gdp_real_growth', 'unemployment_rate', 'cpi_inflation', 'policy_rate'].includes(metric)) {
    const path = '/api/overview?metric=' + metric
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), 45000)
    const pending = fetch(path, {cache:'no-store', referrerPolicy:'no-referrer', signal:controller.signal})
      .catch(() => null).finally(() => clearTimeout(timer))
    window.mpOverview = {path, controller, pending}
  }
}
