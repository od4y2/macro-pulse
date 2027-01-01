export function jobsTitle({headline:a,youth:b,gap}:{headline:number,youth:number,gap:number},zh:boolean){
  if(!a&&!b)return zh?'总体和青年失业率均持平':'Both unemployment rates held steady'
  if(a*b<0)return zh?(a<0?'总体失业率下降，青年失业率却上升':'总体失业率上升，青年失业率却下降'):
    a<0?'Overall unemployment fell but youth unemployment rose':'Overall unemployment rose but youth unemployment fell'
  if(!a||!b)return zh?(b?'总体失业率持平，青年失业率':'青年失业率持平，总体失业率')+((b||a)>0?'上升':'下降'):
    (b?'Overall unemployment held steady, youth unemployment ':'Youth unemployment held steady, overall unemployment ')+((b||a)>0?'rose':'fell')
  const total=Math.abs(a)>Math.abs(b)
  return zh?'两组失业率均'+(a>0?'上升':'下降')+'，'+(!gap?'幅度相同':(total?'总体':'青年')+(a<0?'降幅更大':'变化更大')):
    'Both unemployment rates '+(a>0?'rose':'fell')+(!gap?' equally':total?a<0?', with a larger overall fall':', more overall':', more for youth')
}
