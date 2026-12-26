// Dated, bilingual editorial notes. The cited releases are external to the
// World Bank snapshot and must never enter the model payload or evidence JSON.
type Copy = readonly [zh:string,en:string]
type Source = [Copy,string]
export type Issue = {
  comparison:string[]
  period:Copy
  title:Copy
  thesis:Copy
  chart:{caption:Copy,unit:'%'|'pp'|'k'|'m',rows:[Copy,number][],source:number,note:Copy}
  sections:{title:Copy,body:Copy,reasoning:Copy,refs:number[]}[]
  test:Copy
  sources:Source[]
}

// The editor and contract tests use the same local corpus as the topic service.
import archive from '../countryIssues.json' with { type: 'json' }
export const countryIssues=archive
