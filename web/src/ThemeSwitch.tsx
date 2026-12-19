import { useEffect, useState } from 'react'
import { Moon, Sun } from 'lucide-react'

const key = 'macropulse.theme.v1'
export function ThemeSwitch({zh}:{zh:boolean}) {
  const [dark,setDark]=useState(()=>document.documentElement.dataset.theme==='dark')
  function apply(next:boolean) {
    const theme=next?'dark':'light'
    document.documentElement.dataset.theme=theme
    document.documentElement.style.colorScheme=theme
    setDark(next)
  }
  useEffect(()=>{
    const sync=(e:StorageEvent)=>{
      if(e.key===key || e.key===null) apply(e.newValue==='dark')
    }
    window.addEventListener('storage',sync)
    return ()=>window.removeEventListener('storage',sync)
  },[])
  const title=dark?(zh?'切换至浅色模式':'Use light theme'):(zh?'切换至深色模式':'Use dark theme')
  return <button type="button" className="themeSwitch" aria-label={zh?'深色模式':'Dark theme'}
    title={title} aria-pressed={dark} onClick={()=>{
      apply(!dark)
      try {localStorage.setItem(key,dark?'light':'dark')} catch { /* Use the current tab only. */ }
    }}>
    {dark?<Sun size={17}/>:<Moon size={17}/>}
  </button>
}
