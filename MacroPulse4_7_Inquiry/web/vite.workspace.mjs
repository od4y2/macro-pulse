import { brotliCompressSync, brotliDecompressSync } from 'node:zlib'
import { createHash } from 'node:crypto'
import { minify } from 'terser'
import { pack, styleStartup } from './src/build/staticPack.js'
import { packedText } from './packedText.mjs'
import { copyFileSync, existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { defineConfig, transformWithEsbuild } from 'vite'

// Mirror Vite's static module graph. The HTML already loads the entry and
// its imports. Optional panels and other dynamic imports stay on demand.
function staticScripts(bundle, chunk, seen = new Set()) {
  if (chunk?.type === 'chunk' && !seen.has(chunk.fileName)) {
    seen.add(chunk.fileName)
    for (const file of chunk.imports) staticScripts(bundle, bundle[file], seen)
  }
  return seen
}

// Do not bundle an old F04 public/overview.json or any other local data.
const words=packedText()
export default defineConfig({
  resolve:{dedupe:['preact'],alias:[
    {find:/^react-dom\/client$/,replacement:'preact/compat/client'},
    {find:/^react-dom$/,replacement:'preact/compat'},
    {find:/^react$/,replacement:'preact/compat'},
    {find:/^react\/jsx-runtime$/,replacement:'preact/jsx-runtime'},
  ]},
  // Keep one renderer, including components from react-dom/client and Lucide.
  esbuild:{
    jsx:'transform', jsxFactory:'__h', jsxFragment:'__Fragment',
    jsxInject:'import {h as __h, Fragment as __Fragment} from "preact"'
  },
  publicDir: false,
  build: {
    outDir: '.cache/site',
    target:'es2022',
    minify:'terser',
    terserOptions:{compress:{passes:3},format:{comments:'some'}},

    cssCodeSplit:false,
    rollupOptions:{output:{
      // Combine small modules, but keep data and optional user paths lazy.
      experimentalMinChunkSize:60000,
      onlyExplicitManualChunks:true,
      manualChunks(id){
        // Group shared reading and export tools with their callers. The home
        // route never needs the research editor, private records or reference data.
        if(/\/node_modules\/(preact|react|react-dom|scheduler|lucide-react)\//.test(id))return 'renderer'
        if(!id.includes('/src/'))return
        const file=id.split('/src/').pop().replace(/\.tsx?$/,'')
        // These helpers are static imports of the home study. Leaving them
        // with the optional review modules pulls those modules back into the
        // first visit and creates a circular dependency with the Story chunk.
        if(/^(home\/BackToChart|shared\/evidence|comparison\/comparisonFormat|workspace\/(SaveStudy|ResumeStudy|WeeklyReview|weekly)|research\/(paired\/pairReading|factors\/factorHistory))$/.test(file))return 'Story'
        // Keep the study-only CSS modules beside the importing component.
        // Rollup still treats their imports as side effects after CSS extraction.
        if(['home/topic.css','home/board.css','research/factors/factorReturn.css'].includes(file))return 'Story'
        if(/^(home\/(cross|discovery|Discoveries|Story|MacroBoard|JobsReading|jobsSummary|jobsWindow|boardModel|Topic|topicModel|topicReading|jobsTitle|LaborFigure|TopicTable)|app\/useSupplement|research\/factors\/(factorState|factorRecheck|factorNotice|FactorReturn))$/.test(file))return 'Story'
        if(/^(comparison\/(Challenge|Finding|matrixBrief|MatrixExecutive|Compare|CountryProfile|comparisonTypes|ComparisonCharts|ComparisonSummary)|research\/EconomyStudy|shared\/route)$/.test(file))return 'Compare'
        if(/^(research\/(Review|rateUpdates|exportReceipt|EvidenceStudy|studyDownload|guideCoverage|paired\/(PairEvidence))|workspace\/(JournalView|JudgmentCard|LocalTransfer|transfer|SavedFindings|ReviewFinding|findingReview|journal|judgmentEvidence|judgment|judgmentAdvisor|CurveReplay|curveReplay|PendingFindings|Notebook|notebookArchive|notebookModel|Insights)|charts\/Freeze)$/.test(file))return 'journal'
        if(/^(research\/(Inquiry|inquiry|studyPlan|questionIntent|englishQuestion|questionQualifiers|researchSubjects)|app\/Command)$/.test(file))return 'questions'
        if(file==='home/CrossStudy'||file==='home/cross.css')return 'CrossStudy'
        if(file==='research/ReferencePlan')return 'ReferencePlan'
        if(/^(research\/researchReference|research(Japan|Trade|Wdi)\.json)$/.test(file))return 'researchReference'
        if(/^(research\/(factors\/(FactorStudy|FactorResults|FactorExtension)|policy\/(PolicyResults|PolicyStudy))|workspace\/InsightReview)$/.test(file))return 'FactorStudy'
      },
    }},
  },
  plugins: [words.plugin,{
    name:'workspace-styles',
    // The local shell may start its public reads at the first parser pass.
    // Only the exact compiled bootstrap is admitted by its CSP digest.
    // Hosted shells keep their external script and existing policy.
    generateBundle:{
      order:'post',
      handler(_,bundle){
        const page=bundle['index.html']
        const styles=Object.values(bundle).filter(file=>file.fileName.endsWith('.css'))
        if(!page||styles.length!==1)throw Error('Expected one workspace page and stylesheet')
        const [sheet]=styles
        const link='<link rel="stylesheet" crossorigin href="/'+sheet.fileName+'">'
        if(!page.source.includes(link)||/<\/style/i.test(sheet.source))throw Error('Unsafe or missing stylesheet')
        const [bits,size,start]=pack(sheet.source)
        const dictionary=pack(words.text()).join(':')
        page.source=page.source.replace(link,()=>'<meta data-words="'+dictionary+'"><style data-sheet="'+size+':'+start+':'+bits+'"></style>')
        delete bundle[sheet.fileName]
        if(process.env.MP_OFFLINE_SHELL==='1'){
          const boot=Object.values(bundle).find(f=>f.type==='asset'&&f.names.includes('startup.js'))
          const src='<script src="/'+boot.fileName+'"'
          const line=page.source.split('\n').find(row=>row.includes(src))
          if(!line||!line.endsWith('></script>')||/<\/script/i.test(boot.source))throw Error('Invalid bootstrap')
          const code=boot.source.trim()
          const pin=createHash('sha256').update(code).digest('base64')
          const early=line.replace(src,'<script data-start="'+pin+'"').replace('></script>',()=>'>'+code+'</script>')
          const charset='<meta charset="UTF-8"/>'
          page.source=page.source.replace(charset,'').replace(line,()=>charset+'\n'+early)
          delete bundle[boot.fileName]
        }
      },
    },
  },{
    name: 'workspace-branding',
    async buildStart(){
      // A standalone notice survives minification and is never on the critical path.
      this.emitFile({type:'asset',fileName:'assets/csv-license.txt',
        source:readFileSync(resolve('node_modules/@vanillaes/csv/LICENSE'))})
      this.emitFile({type:'asset',fileName:'assets/preact-license.txt',
        source:readFileSync(resolve('node_modules/preact/LICENSE'))})
      // Keep early data loading and palette selection in one versioned request.
      // Optional preference and preload hints cannot prevent the document
      // from installing its stylesheet and literal dictionary.
      const hints=['initialTheme','initialOverview']
        .map(file=>readFileSync(resolve('src',file+'.js'),'utf8')).join('\n')
      const startup='try{'+hints+'}finally{'+styleStartup()+'}'
      const {code}=await transformWithEsbuild(startup,'startup.js',{minify:true,target:'es2022'})
      const packed=await minify(code,{compress:{passes:3}})
      this.emitFile({type:'asset',name:'startup.js',source:packed.code})
    },
    transformIndexHtml(_html,ctx) {
      const startup=Object.values(ctx.bundle??{}).find(f=>f.type==='asset'&&f.names.includes('startup.js'))
      if(!startup)throw new Error('Workspace startup script missing')
      const entry = staticScripts(ctx.bundle, ctx.chunk)
      function routeFiles(source) {
        const route = Object.values(ctx.bundle).find(f=>f.type==='chunk' && [f.facadeModuleId,...Object.keys(f.modules??{})].some(id=>id?.endsWith('/src/'+source)))
        return [...staticScripts(ctx.bundle, route)].filter(file=>!entry.has(file)).map(file=>'/'+file).join(' ')
      }
      const pin=resolve('.cache/batch.json')
      const batch=existsSync(pin)&&JSON.parse(readFileSync(pin,'utf8')).batch_id
      return [{ tag: 'script', attrs: {
        src: '/'+startup.fileName, referrerpolicy:'no-referrer',
        'data-batch':/^[a-f0-9]{64}$/.test(batch)?batch:undefined,
        'data-story':routeFiles('home/Story.tsx'),
        'data-compare':routeFiles('comparison/Compare.tsx'),
        'data-guide':routeFiles('research/views.ts'),
        'data-factors':routeFiles('research/factors/FactorStudy.tsx')
      }, injectTo: 'head-prepend' }]
    },
    // Store the same content-encoded representation that the offline server
    // used to generate at each startup. Every module stays in site/assets,
    // including optional chunks. No loader, evaluation or CSP change.
    generateBundle:{order:'post',handler(_,bundle){
      if(process.env.MP_OFFLINE_SHELL!=='1')return
      for(const [file,chunk] of Object.entries(bundle)){
        if(chunk.type!=='chunk'||!file.endsWith('.js'))continue
        if(/sk-(?:ws-)?[a-zA-Z0-9_.~-]{18,}|postgres(?:ql)?(?:\+psycopg)?:\/\/[^\s/]+:[^\s/]+@|-----BEGIN [A-Z ]*PRIVATE KEY-----|\/Users\/[^/ ]+\/|gh[pousr]_[A-Za-z0-9]{30,}/.test(chunk.code))throw Error('Review '+file)
        const input=Buffer.from(chunk.code),source=brotliCompressSync(input)
        if(!brotliDecompressSync(source).equals(input))throw Error('Module changed '+file)
        this.emitFile({type:'asset',fileName:file+'.br',source})
        delete bundle[file]
      }
    }},
    writeBundle(options) {
      for (const name of ['pulse.svg', 'macropulse.svg', 'favicon.svg']) {
        const source = resolve('public', name)
        if (existsSync(source)) copyFileSync(source, resolve(options.dir, name))
      }
    },
  }],
})
