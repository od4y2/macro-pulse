export const download=(name:string,raw:string)=>{
  const link=document.createElement('a')
  link.href=URL.createObjectURL(new Blob([raw],{type:'application/json'}))
  link.download=name+'.json'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),1500)
}
