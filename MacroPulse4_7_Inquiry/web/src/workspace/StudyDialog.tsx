import { originalQuestion } from '../research/annualQuestion.ts'
import { useLanguage } from '../shared/Language.tsx'
import { makeStudy, validStudy, type StudyProps } from './studyEvidence.ts'
import { rememberCheck } from './studyReview.ts'
import { studyTitle } from './studyReading.ts'
import type { CrossProps, Confirm } from './SaveStudy.tsx'
import { validCross } from './crossEvidence.ts'
import { SaveFinding } from './SaveFinding.tsx'

export default function Compose({input,close}:{input:StudyProps|CrossProps,close:Confirm}){
  const {zh}=useLanguage()
  if('data' in input){
    const data={...input.data,target:input.target}
    if(validCross(data))return <SaveFinding e={{kind:'cross',data}} compose={close}/>
    return <span role="alert">{zh?'无法核实，不保存。':'Could not verify. Not saved.'}</span>
  }
  const data=makeStudy(input)
  if(data?.topic==='jobs'&&(data.year===data.end||history.state?.jobOrigin===data.end))data.originalYear=data.end
  if(!data||!validStudy(data))return <span role="alert">{zh?'原值或版本无法复算，暂不能保存。':'Inputs could not be verified. Saving paused.'}</span>
  return <SaveFinding key={data.stamp.batch+data.year+data.topic+data.country+data.alternate+data.swapped+data.sample}
    e={{kind:'study',data}} question={data.topic==='shares'&&originalQuestion()||studyTitle(data,zh)} compose={saved=>{
      if(saved)rememberCheck(data,input)
      close(saved)
    }}/>
}
