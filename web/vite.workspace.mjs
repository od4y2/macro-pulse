import { copyFileSync, existsSync } from 'node:fs'
import { resolve } from 'node:path'
import { defineConfig } from 'vite'

// Do not bundle an old F04 public/overview.json or any other local data.
export default defineConfig({
  publicDir: false,
  build: { outDir: '.cache/site' },
  plugins: [{
    name: 'workspace-branding',
    // A blocking local script selects the initial palette before the first paint.
    transformIndexHtml() {
      return [{ tag: 'script', attrs: { src: '/assets/initialTheme.js' }, injectTo: 'head-prepend' }]
    },
    writeBundle(options) {
      copyFileSync(resolve('src/initialTheme.js'), resolve(options.dir, 'assets/initialTheme.js'))
      for (const name of ['pulse.svg', 'macropulse.svg', 'favicon.svg']) {
        const source = resolve('public', name)
        if (existsSync(source)) copyFileSync(source, resolve(options.dir, name))
      }
    },
  }],
})
