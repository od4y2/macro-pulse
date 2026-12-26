const assert = require('node:assert/strict')
const { resolve } = require('node:path')
const { test } = require('node:test')
const scan = require('./scan.cjs')
const ts = require(resolve(process.env.MP42_TYPESCRIPT || 'web/node_modules/typescript'))

const base = 'src/web/src/'
const entry = base + 'main.tsx'
const fixture = files => scan(ts, { files }, text => text)

test('the six-branch chain and nested function retain the historical AST counts', () => {
  const file = 'root/check.js'
  const source = [
    'function outer(i) {',
    '  if(i===0) return; else if(i===1) return; else if(i===2) return;',
    '  else if(i===3) return; else if(i===4) return; else if(i===5) return;',
    '  const inside = j => j<1 ? 1 : j<2 ? 2 : 3',
    '  try { for (;;) switch(i){ case 0: break } } catch {}',
    '}'
  ].join('\n')
  const { functions } = fixture({ [file]: source }).files[file]
  assert.deepEqual(functions.map(f => [f.name, f.line, f.branches, f.chain]),
    [['outer', 1, 9, 6], ['inside', 4, 2, 2]])
})

test('startup, Python, CSS, dynamic and type-only references have distinct roles', () => {
  const { issues } = fixture({
    [entry]: "import './style.css'; import('./lazy.ts'); export {type T} from './types.ts'",
    [base + 'style.css']: "@import url('nested.css'); /*url(missing.png)*/",
    [base + 'nested.css']: ".flag {background:url(./image.webp?v=2)}",
    [base + 'image.webp']: '',
    [base + 'lazy.ts']: "import './main.tsx'",
    [base + 'types.ts']: "import './main.tsx'; export type T = number",
    'src/web/vite.workspace.mjs': "const startup = ['boot'].map(x => x + '.js').join('')",
    [base + 'boot.js']: "void 0",
    'src/web/supplement.py': "records = _table('records.json')",
    [base + 'records.json']: '{}'
  })
  assert.deepEqual(issues, [])
})

test('shared imports, runtime cycle, case mismatch and unreachable file are independent errors', () => {
  const { issues } = fixture({
    [entry]: "import './shared/ui.ts'; import './PANEL.ts'",
    [base + 'shared/ui.ts']: "import '../main.tsx'",
    [base + 'panel.ts']: ''
  })
  assert.deepEqual(issues.filter(x => x.severity === 'error').map(x => x.kind).sort(),
    ['reverse-dependency', 'runtime-cycle', 'unreachable', 'unresolved'])
})

test('a rename re-resolves cached references without reading unchanged content', () => {
  const old = fixture({ [entry]: "import './old.ts'", [base + 'old.ts']: '' })
  const files = { [entry]: null, [base + 'new.ts']: '' }
  const result = scan(ts, { files, cache: old.files }, text => {
    assert.notEqual(text, null)
    return text
  })
  assert.deepEqual(result.issues.map(x => x.kind).sort(), ['unreachable', 'unresolved'])
})

test('runtime packages include scoped subpaths but not builtins or type declarations', () => {
  const { files } = fixture({
    [entry]: "import 'node:fs'; import {type X} from 'a'; export type {Y} from 'b'; " +
      "import {type Z, z} from '@scope/shared/path'; import('@scope/dynamic/m'); require('other/lib')"
  })
  assert.deepEqual(files[entry].packages, ['@scope/dynamic', '@scope/shared', 'other'])
})

test('substantial equal bodies are flagged for review without including source text', () => {
  const body = '{ const privateValue = "' + 'x'.repeat(150) + '"; const size = privateValue.length; return size; }'
  const { issues } = fixture({ [entry]: 'function a()' + body + ' function b()' + body })
  assert.equal(issues.length, 1)
  assert.equal(issues[0].kind, 'duplicate-body')
  assert.equal(issues[0].severity, 'review')
  assert(!issues[0].detail.includes('privateValue'))
})

test('syntax errors never become empty complexity results', () => {
  assert.throws(() => fixture({ [entry]: 'function broken(' }), /main.tsx:1/)
})
