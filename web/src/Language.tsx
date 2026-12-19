import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { translate, type Locale } from './messages.ts'
import { ThemeSwitch } from './ThemeSwitch.tsx'
import './language.css'

const key='macropulse.locale.v1'
function readLanguage():Locale {
  try{return localStorage.getItem(key)==='en'?'en':'zh'} catch{return 'zh'}
}
const Language=createContext<{lang:Locale,change:(locale:Locale)=>void}>({lang:'zh',change:()=>{}})

export function LanguageProvider({children}:{children:ReactNode}) {
  const [lang,set]=useState(readLanguage)
  useEffect(()=>{
    document.documentElement.lang=lang==='zh'?'zh-CN':'en'
    const sync=(event:StorageEvent)=>{if(event.key===key || event.key===null)set(readLanguage())}
    window.addEventListener('storage',sync)
    return ()=>window.removeEventListener('storage',sync)
  },[lang])
  function change(locale:Locale){
    set(locale)
    try{ localStorage.setItem(key,locale) } catch { /* session-only preference */ }
  }
  return <Language.Provider value={{lang,change}}>{children}</Language.Provider>
}
export function useLanguage(){
  const {lang}=useContext(Language)
  return {lang,zh:lang==='zh',tr:translate[lang]}
}
export function LanguageSwitch(){
  const {lang,change}=useContext(Language)
  return <div className="preferences"><div className="languageSwitch" role="group" aria-label={lang==='zh'?'界面语言':'Language'}>
    <button type="button" lang="zh-CN" aria-pressed={lang==='zh'} onClick={()=>change('zh')}>中文</button>
    <button type="button" lang="en" aria-label="English" aria-pressed={lang==='en'} onClick={()=>change('en')}>EN</button>
  </div><ThemeSwitch zh={lang==='zh'}/></div>
}
