import { BookOpenCheck, ChartColumn, FileText, ChartSpline, FolderHeart, History, House, LayoutDashboard, MapPin, MessageCircleQuestion, NotebookText, PackageCheck } from 'lucide-react'

export const pages = {
  overview:['Overview',LayoutDashboard],
  country:['Country view',MapPin],
  comparison:['Comparison view',ChartColumn],
  research:['Ask & analyze',ChartSpline],
  provenance:['Provenance view',History],
  briefing:['Macro briefing',NotebookText],
} as const
export type Page = keyof typeof pages

export const destinations = {
  story:['Economic overview', House],
  ...pages,
  daily:['Daily Macro Brief', FileText],
  desk:['My workspace', FolderHeart],
  journal:['My judgments', BookOpenCheck],
  guide:['Ask a question', MessageCircleQuestion],
  review:['Verify research ZIPs', PackageCheck],
} as const
export type Destination = keyof typeof destinations
export const sections = [
  ['Workspace', ['story','overview','daily','research']],
  ['Analysis', ['country','comparison','provenance','briefing']],
  ['Personal', ['desk','journal']],
] as const
export const shortcuts = [
  ['story','首页','Home'], ['overview','查数','Data'], ['daily','日报','Daily'],
  ['research','分析','Analyze'], ['desk','我的','Saved'],
] as const
export const searchTerms:Record<Destination,string> = {
  story:'专题 青年就业 首页 labor labour',
  overview:'数据探索 趋势 查数 指标概览 explore data trends metrics',
  country:'国家 经济体 数据 历史 country profile',
  comparison:'对比 比较 排名 热图 compare heatmap',
  provenance:'原始 来源 版本 历史 回放 source revision',
  briefing:'AI 简报 AI briefing 模板 摘要 报告 summary',
  daily:'日报 每日 新闻 资料 news',
  research:'研究室 Research lab 回归 多因素 相关性 模型 指标配对 案例库 regression factors correlation cases',
  desk:'收藏 保存 方案 跟踪 提醒 备份 saved watchlist alerts',
  journal:'判断日志 记录 journal',
  guide:'中文 英文 英语 中英文 提问 问题 引导 ask question English Chinese',
  review:'复核 研究包 对比 校验 zip',
}
