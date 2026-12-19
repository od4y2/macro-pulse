import { createRoot } from 'react-dom/client'
import { App } from './App.tsx'

// Open saved links for retired panels in the underlying workspace.
const url = new URL(location.href)
if (url.searchParams.has('panel') && url.searchParams.get('panel') !== 'desk') {
  url.searchParams.delete('panel')
  history.replaceState(history.state, '', url)
}

createRoot(document.getElementById('root')!).render(
  <App logo={
    <img src="/macropulse.svg" alt="MacroPulse" width="240" height="44"
      style={{ display: 'block', maxWidth: '100%', height: 'auto' }} />
  } />,
)
