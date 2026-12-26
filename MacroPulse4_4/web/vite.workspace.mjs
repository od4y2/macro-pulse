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
    terserOptions:{compress:{passes:2},format:{comments:'some'}},

    cssCodeSplit:false,
    rollupOptions:{output:{
      // Combine small modules, but keep data and optional user paths lazy.
      experimentalMinChunkSize:60000,
      onlyExplicitManualChunks:true,
      manualChunks(id){
        if(/\/src\/home\/(Story|MacroBoard|JobsReading|jobsSummary|jobsWindow|boardModel|Topic|topicModel|topicReading)\.tsx?$/.test(id))return 'Story'
        if(/\/src\/(?:research|workspace)\/(Review|JournalView|JudgmentCard|journal|judgmentEvidence|judgment|judgmentAdvisor|exportReceipt|CurveReplay|curveReplay)\.tsx?$/.test(id))return 'journal'
        if(/\/src\/research\/(studyPlan|questionIntent|englishQuestion|questionQualifiers|researchSubjects)\.ts$/.test(id)||id.endsWith('/app/Command.tsx'))return 'questions'
        if(id.endsWith('/src/research/ReferencePlan.tsx'))return 'ReferencePlan'
        if(/\/src\/(research\/researchReference\.ts|research(?:Japan|Trade|Wdi)\.json)$/.test(id))return 'researchReference'
        if(id.endsWith('/src/research/factors/FactorStudy.tsx'))return 'FactorStudy'
        // Keep the renderer independent of the requested view.
        if(/\/node_modules\/(preact|react|react-dom|scheduler|lucide-react)\//.test(id))return 'renderer'
        if(/\/src\/(?:workspace|research\/paired|charts)\/(Notebook|notebookArchive|notebookModel|PairEvidence|pairReading|Freeze)\.tsx?$/.test(id))return 'evidence'
      },
    }},
  },
  plugins: [packedText(),{
    name:'workspace-styles',
    // Transfer the single stylesheet alongside the document. Keep all JS
    // external and below the existing self-only script policy.
    generateBundle:{
      order:'post',
      handler(_,bundle){
        const page=bundle['index.html']
        const styles=Object.values(bundle).filter(file=>file.fileName.endsWith('.css'))
        if(!page||styles.length!==1)throw Error('Expected one workspace page and stylesheet')
        const [sheet]=styles
        const link='<link rel="stylesheet" crossorigin href="/'+sheet.fileName+'">'
        if(!page.source.includes(link)||/<\/style/i.test(sheet.source))throw Error('Unsafe or missing stylesheet')
        page.source=page.source.replace(link,()=>'<style>'+sheet.source+'</style>')
        delete bundle[sheet.fileName]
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
      const startup=['initialTheme','initialOverview']
        .map(file=>readFileSync(resolve('src',file+'.js'),'utf8')).join('\n')
      const {code}=await transformWithEsbuild(startup,'startup.js',{minify:true,target:'es2022'})
      this.emitFile({type:'asset',name:'startup.js',source:code})
    },
    transformIndexHtml(_html,ctx) {
      const startup=Object.values(ctx.bundle??{}).find(f=>f.type==='asset'&&f.names.includes('startup.js'))
      if(!startup)throw new Error('Workspace startup script missing')
      const entry = staticScripts(ctx.bundle, ctx.chunk)
      function routeFiles(source) {
        const route = Object.values(ctx.bundle).find(f=>f.type==='chunk' && f.facadeModuleId?.endsWith('/src/'+source))
        return [...staticScripts(ctx.bundle, route)].filter(file=>!entry.has(file)).map(file=>'/'+file).join(' ')
      }
      const pin=resolve('.cache/batch.json')
      const batch=existsSync(pin)&&JSON.parse(readFileSync(pin,'utf8')).batch_id
      return [{ tag: 'script', attrs: {
        src: '/'+startup.fileName, referrerpolicy:'no-referrer',
        'data-batch':/^[a-f0-9]{64}$/.test(batch)?batch:undefined,
        'data-story':routeFiles('home/Story.tsx'),
        'data-compare':routeFiles('comparison/Compare.tsx'),
        'data-guide':routeFiles('research/views.ts')
      }, injectTo: 'head-prepend' }]
    },
    writeBundle(options) {
      for (const name of ['pulse.svg', 'macropulse.svg', 'favicon.svg']) {
        const source = resolve('public', name)
        if (existsSync(source)) copyFileSync(source, resolve(options.dir, name))
      }
    },
  }],
})
