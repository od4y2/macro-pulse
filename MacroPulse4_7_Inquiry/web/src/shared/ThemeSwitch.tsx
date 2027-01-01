import { createContext, useContext, useLayoutEffect, useState, useSyncExternalStore, type ReactNode } from 'react'
import { Moon, Sun } from 'lucide-react'

const key = 'macropulse.theme.v1'
type Mode = 'system' | 'light' | 'dark'
const Theme = createContext<{mode:Mode, dark:boolean, choose:(mode:Mode)=>void} | null>(null)

function readMode():Mode {
  try {
    const saved=localStorage.getItem(key)
    if(saved==='dark'||saved==='light')return saved
  } catch { /* Manual changes still work in this tab. */ }
  return 'system'
}

const system=typeof window==='undefined'?null:window.matchMedia('(prefers-color-scheme: dark)')
function subscribeSystem(update:()=>void) {
  system?.addEventListener('change',update)
  return ()=>system?.removeEventListener('change',update)
}
const systemDark=()=>system?.matches??false

export function ThemeProvider({children}:{children:ReactNode}) {
  const [mode,setMode]=useState(readMode)
  const prefersDark=useSyncExternalStore(subscribeSystem,systemDark,systemDark)
  const dark=mode==='system'?prefersDark:mode==='dark'
  useLayoutEffect(()=>{
    const theme=dark?'dark':'light'
    document.documentElement.dataset.theme=theme
    document.documentElement.style.colorScheme=theme
  },[dark])
  useLayoutEffect(()=>{
    function sync(event:StorageEvent) {
      if(event.key===key || event.key===null)setMode(readMode())
    }
    window.addEventListener('storage',sync)
    return ()=>window.removeEventListener('storage',sync)
  },[])
  function choose(next:Mode) {
    setMode(next)
    try {
      if(next==='system')localStorage.removeItem(key)
      else localStorage.setItem(key,next)
    } catch { /* Use the current tab only. */ }
  }
  return <Theme.Provider value={{mode,dark,choose}}>{children}</Theme.Provider>
}

export function ThemePreference({zh,compact=false}:{zh:boolean,compact?:boolean}) {
  const {mode,dark,choose}=useContext(Theme)!
  const auto=mode==='system'
  const follow=zh?'跟随系统外观':'Follow system appearance'
  return <button type="button" className={compact?'themeAuto':'secondary themeFollow'} aria-label={follow} aria-pressed={auto}
    onClick={()=>choose(auto?(dark?'dark':'light'):'system')}>
      {compact?(zh?'自动':'Auto'):follow+(auto?(zh?' · 已开启':' · On'):(zh?' · 已关闭':' · Off'))}
    </button>
}

export function ThemeSwitch({zh}:{zh:boolean}) {
  const {dark,choose}=useContext(Theme)!
  const title=dark?(zh?'切换至浅色模式':'Use light theme'):(zh?'切换至深色模式':'Use dark theme')
  return <div className="themePicker" role="group" aria-label={zh?'外观':'Appearance'}>
    <ThemePreference zh={zh} compact/>
    <button type="button" className="themeSwitch" aria-label={zh?'深色模式':'Dark theme'}
      title={title} aria-pressed={dark} onClick={()=>choose(dark?'light':'dark')}>
      {dark?<Sun size={17}/>:<Moon size={17}/>}
    </button>
  </div>
}
