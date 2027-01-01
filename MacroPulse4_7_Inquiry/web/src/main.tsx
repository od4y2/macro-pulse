import { createRoot } from 'react-dom/client'
import { preferredLab } from './home/DefaultPage.tsx'
import { App } from './app/App.tsx'
import { Story } from './app/views.ts'

const url = new URL(location.href)
// Old standalone links should behave like opening the site, including saved start preferences.
if (url.searchParams.get('demo') === '1') {
  url.searchParams.delete('demo')
  if ([...url.searchParams.keys()].every(key => ['country','peer','metric','year'].includes(key))) {
    url.search = ''
  }
  history.replaceState(history.state, '', url)
}
if (!url.search && !url.hash && preferredLab()) history.replaceState(history.state,'','?page=research')
// Open saved links for retired panels in the underlying workspace.
if (url.searchParams.has('panel') && url.searchParams.get('panel') !== 'desk') {
  url.searchParams.delete('panel')
  if(!url.search)url.searchParams.set('page','overview')
  history.replaceState(history.state, '', url)
}

function mount(){
  createRoot(document.getElementById('root')!).render(
  <App logo={
    <img src="/macropulse.svg" alt="MacroPulse" width="240" height="44"
      style={{ display: 'block', maxWidth: '100%', height: 'auto' }} />
  } />,
)
}

// When the public catalogue has arrived and the study is already being
// imported, let that import settle before constructing a temporary page.
// Never wait on data, and bound even a stalled module to one short task.
if(window.mpOverview?.early&&window.mpJob?.path.startsWith('/api/labor?')&&
    (!location.search||new URLSearchParams(location.search).get('story')==='jobs')){
  let started=false
  function once(){
    if(started)return
    started=true
    clearTimeout(tick)
    mount()
  }
  const tick=setTimeout(once,24)
  Story.preload().then(once,once)
}else mount()
