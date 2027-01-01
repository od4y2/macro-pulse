import type { CSSProperties } from 'react'
import br from 'flag-icons/flags/4x3/br.svg'
import cn from 'flag-icons/flags/4x3/cn.svg'
import de from 'flag-icons/flags/4x3/de.svg'
import gb from 'flag-icons/flags/4x3/gb.svg'
import ind from 'flag-icons/flags/4x3/in.svg'
import jp from 'flag-icons/flags/4x3/jp.svg'
import kr from 'flag-icons/flags/4x3/kr.svg'
// Same flag-icons artwork packed by tools/pack_flag.cjs for small badges.
import mx from './mx.webp?inline'
import us from 'flag-icons/flags/4x3/us.svg'
import za from 'flag-icons/flags/4x3/za.svg'

const flags:Record<string,string> = {BRA:br,CHN:cn,DEU:de,GBR:gb,IND:ind,JPN:jp,KOR:kr,MEX:mx,USA:us,ZAF:za}
export function Flag({iso}:{iso:string}) {
  return flags[iso] && <img className="flag" width="24" height="18" src={flags[iso]} alt=""/>
}

// Keep the option text usable for type-ahead and native pickers.
export function EconomyOption({iso,name,withCode=false}:{iso:string,name:string,withCode?:boolean}){
  const style=flags[iso]?{'--flag-image':'url("'+flags[iso]+'")'} as CSSProperties:undefined
  return <option className="economyOption" value={iso} style={style} data-code={withCode?undefined:iso}>
    {withCode?name+' · '+iso:name}
  </option>
}
