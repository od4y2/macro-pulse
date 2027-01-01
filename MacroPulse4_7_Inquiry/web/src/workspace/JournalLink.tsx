import { BookOpen } from 'lucide-react'
import { localLink } from '../app/workspaceRoutes.ts'
import { useLanguage } from '../shared/Language.tsx'

export const journalRoute='?page=research&journal=1'

export function JournalLink(){
  const {zh}=useLanguage()
  return <a className="jLink" href={journalRoute} onClick={localLink}><BookOpen size={16}/>{zh?'我的判断':'My judgments'}</a>
}

export function backupBoundary(zh:boolean) {
  return zh?'请在「本机迁移」勾选私人记录，带走判断、证据和复查版本。':
    'Include private records in local transfer to take your evidence and review history with you.'
}
