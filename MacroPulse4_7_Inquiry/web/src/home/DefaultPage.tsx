import { useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { startKey as preference } from '../app/resumeView.ts'

export function preferredLab(){
  try{return localStorage.getItem(preference)==='research'}catch{return false}
}

export function DefaultPage(){
  const {zh}=useLanguage()
  const [on,set]=useState(preferredLab)
  const [failed,fail]=useState(false)
  return <label className="startPref">
    <input type="checkbox" checked={on} onChange={e=>{
      try{localStorage.setItem(preference,on?'story':'research');set(!on);fail(false)}
      catch{e.currentTarget.checked=on;fail(true)}
    }}/>
    {zh?'启动时打开「提问与分析」':'Start in Ask & analyze'}
    {failed && (zh?' · 浏览器未允许保存':' · Preferences unavailable')}
  </label>
}
