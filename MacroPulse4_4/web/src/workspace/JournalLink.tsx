import { BookOpen } from 'lucide-react'
import { localLink } from '../app/workspaceRoutes.ts'
import { useLanguage } from '../shared/Language.tsx'

export const journalRoute='?page=research&journal=1'

export function JournalLink(){
  const {zh}=useLanguage()
  return <a className="jLink" href={journalRoute} onClick={localLink}><BookOpen size={16}/>{zh?'我的判断':'My judgments'}</a>
}

export function backupBoundary(zh:boolean) {
  return zh?'工作台、旧版判断和多因素历史备份均不含 4.1 比较及研究判断与证据。':
    'Workspace, legacy judgment and factor history backups exclude 4.1 judgments and their evidence.'
}
