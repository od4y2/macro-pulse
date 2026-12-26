import type { Snapshot } from '../shared/model.ts'
import type { Case } from './researchTypes.ts'

// The pair response already includes these public descriptors. Never cache
// an actual report or carry a registry across snapshot changes.
export const caseCatalogs=new WeakMap<Snapshot,Case[]>()
