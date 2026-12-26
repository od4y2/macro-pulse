export function jobsTitle({headline,youth,gap}:{headline:number,youth:number,gap:number},zh:boolean){
  return headline*youth<0?(zh?
    (headline<0?'总体失业率下降，青年失业率却在上升':'总体失业率上升，青年失业率却在下降'):
    (headline<0?'Youth unemployment rose as the total rate fell':'Youth unemployment fell as the total rate rose')):
    !gap?(zh?'青年和总体失业率变动幅度相同':'Youth and overall unemployment moved by the same amount'):
    headline&&youth?(zh?(headline>0?'两组失业率都在上升，':'两组失业率都在下降，')+
      (Math.abs(headline)>Math.abs(youth)?'总体变化更大':'青年变化更大'):
      'Both rates '+(headline>0?'rose':'fell')+', with a larger change '+(Math.abs(headline)>Math.abs(youth)?'overall':'among young people')):
      zh?(youth?'总体失业率持平，青年失业率':'青年失业率持平，总体失业率')+((youth||headline)>0?'上升':'下降'):
        (youth?'Only youth unemployment ':'Only overall unemployment ')+((youth||headline)>0?'rose':'fell')
}
