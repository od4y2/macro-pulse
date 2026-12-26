import { execFile } from 'node:child_process'
import { homedir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'

const web = fileURLToPath(new URL('.', import.meta.url))
const python = process.env.MACROPULSE_PYTHON || join(homedir(), 'venvs/mp-dev/bin/python')
const keyPattern = /^\d{4}-\d{2}-\d{2}-\d{6}-[a-f0-9]{6}$/

// Only expose published records, never mount the archive directory as static files.
function installDaily(server) {
  server.middlewares.use('/api/daily', (req, res) => {
    res.setHeader('Cache-Control','no-store')
    res.setHeader('X-Content-Type-Options','nosniff')
    const reject = status => { res.writeHead(status, {'Content-Type':'application/json'}); res.end('{}') }
    if (req.method !== 'GET') return reject(405)
    if (req.headers['sec-fetch-site'] === 'cross-site') return reject(403)
    const url = new URL(req.url, 'http://localhost')
    const edition = url.searchParams.get('edition') || ''
    const download = url.pathname === '/download'
    if (url.pathname !== '/' && !download) return reject(404)
    if ((download || edition) && !keyPattern.test(edition)) return reject(400)
    execFile(python, ['-B', join(web,'daily_reader.py'), edition, download?'download':'read'], {
      env:{...process.env, PYTHONPATH:join(web,'../src'), PYTHONIOENCODING:'utf-8'},
      maxBuffer:8*1024*1024, timeout:10000,
    }, (error, content) => {
      if (error) return reject(error.code===4 ? 404 : 503)
      if (download) res.setHeader('Content-Disposition','attachment; filename="Daily-'+edition+'.html"')
      res.setHeader('Content-Type', (download?'text/html':'application/json')+'; charset=utf-8')
      res.end(content)
    })
  })
}
export default defineConfig({
  server:{cors:false}, preview:{cors:false},
  plugins:[{name:'macropulse-daily', configureServer:installDaily, configurePreviewServer:installDaily}],
})
