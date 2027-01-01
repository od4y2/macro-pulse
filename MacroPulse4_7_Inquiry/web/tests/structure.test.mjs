// Verify the source dependencies, including the pages Vite only loads on demand.
import assert from 'node:assert/strict'
import {readdirSync, readFileSync} from 'node:fs'
import {dirname, join, normalize} from 'node:path'
import test from 'node:test'
import {fileURLToPath} from 'node:url'
import ts from 'typescript'

const root = fileURLToPath(new URL('../src', import.meta.url))
const files = new Set(readdirSync(root, {recursive:true}).filter(f=>/\.(?:tsx?|css|json|webp)$/.test(f)))

test('workspace modules resolve with exact case and stay reachable without runtime import cycles', () => {
  const visited = new Set()
  const edges = new Map()
  function scan(file) {
    if (visited.has(file)) return
    visited.add(file)
    if (!/\.tsx?$/.test(file)) return
    const source = ts.createSourceFile(file,readFileSync(join(root,file),'utf8'),ts.ScriptTarget.Latest)
    const imports = new Set()
    edges.set(file,imports)
    function collect(node) {
      let specifier, runtime = false
      if (ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) {
        specifier = node.moduleSpecifier
        const clause = node.importClause
        const named = clause?.namedBindings
        runtime = !node.isTypeOnly && !clause?.isTypeOnly &&
          (!named || clause.name || !ts.isNamedImports(named) || named.elements.some(e=>!e.isTypeOnly))
      } else if (ts.isCallExpression(node) && node.expression.kind === ts.SyntaxKind.ImportKeyword) {
        specifier = node.arguments[0]
      }
      if (specifier && ts.isStringLiteral(specifier) && specifier.text.startsWith('.')) {
        const target = normalize(join(dirname(file),specifier.text.split('?')[0]))
        assert.ok(files.has(target), file+' → '+target)
        if (file.startsWith('shared/')) assert.ok(target.startsWith('shared/'), file+' → '+target)
        if (runtime) imports.add(target)
        scan(target)
      }
      ts.forEachChild(node,collect)
    }
    collect(source)
  }
  scan('main.tsx')
  // Reference series are read by the Python endpoint, outside the JS graph.
  const endpoint=readFileSync(join(root,'../supplement.py'),'utf8')
  for(const [,name] of endpoint.matchAll(/_table\("([^"]+\.json)"\)/g)){
    assert.ok(files.has(name),'supplement.py → '+name)
    scan(name)
  }
  const done = new Set()
  function check(file, chain) {
    if (done.has(file)) return
    assert.ok(!chain.includes(file), [...chain,file].join(' → '))
    for (const dep of edges.get(file) ?? []) check(dep,[...chain,file])
    done.add(file)
  }
  for (const file of edges.keys()) check(file,[])
  assert.deepEqual([...files].filter(f=>!visited.has(f)),[], 'Unreachable files in src/')
})
