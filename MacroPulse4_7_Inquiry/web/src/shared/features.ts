import { hosted } from './runtime.ts'

// Public visitors get the complete release. Local previews retain per-tab
// switches for comparing old research paths without changing shared URLs.
export function groups(browser:boolean, enabled:string){
  const A=browser&&enabled.includes('A')
  return {A,B:A&&enabled.includes('B'),C:A&&enabled.includes('C')}
}
function selection(){
  try{return sessionStorage.getItem('mp41')??'ABC'}catch{return 'ABC'}
}
export const features=groups(typeof location!=='undefined',hosted?'ABC':selection())
