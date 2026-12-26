import { copyFileSync, existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { defineConfig } from 'vite'

// Do not bundle an old F04 public/overview.json or any other local data.
export default defineConfig({
  publicDir: false,
  build: {
    outDir: '.cache/site',
    rollupOptions:{output:{manualChunks:{react:['react','react-dom/client']}}},
  },
  plugins: [{
    name: 'workspace-branding',
    buildStart(){
      // Keep early data loading and palette selection in one versioned request.
      this.emitFile({type:'asset',name:'startup.js',source:['initialTheme','initialOverview']
        .map(file=>readFileSync(resolve('src',file+'.js'),'utf8')).join('\n')})
    },
    transformIndexHtml(_html,ctx) {
      const startup=Object.values(ctx.bundle??{}).find(f=>f.type==='asset'&&f.names.includes('startup.js'))
      if(!startup)throw new Error('Workspace startup script missing')
      return [{ tag: 'script', attrs: { src: '/'+startup.fileName,referrerpolicy:'no-referrer' }, injectTo: 'head-prepend' }]
    },
    writeBundle(options) {
      for (const name of ['pulse.svg', 'macropulse.svg', 'favicon.svg']) {
        const source = resolve('public', name)
        if (existsSync(source)) copyFileSync(source, resolve(options.dir, name))
      }
    },
  }],
})
