// One parse per changed file. Resolve the entire graph again, including cached edges.
const { createHash } = require('node:crypto')
const { readFileSync } = require('node:fs')
const { posix: path } = require('node:path')
const { isBuiltin } = require('node:module')

const source = 'src/web/src/'
const vite = 'src/web/vite.workspace.mjs'
const supplement = 'src/web/supplement.py'
const script = /\.[cm]?[jt]sx?$/
const asset = /\.(?:css|json|webp|svg|png|jpe?g|woff2?)$/

function functionRow(ts, node, tree, line, printer) {
  const name = node.name?.getText(tree) || node.parent.name?.getText(tree) || 'anonymous'
  const row = { name, line, branches: 0, chain: 0 }
  // Hash substantial bodies only. Keep identifiers and literal values intact.
  if (node.body.statements?.length >= 3 && node.body.getWidth(tree) >= 160) {
    const body = printer.printNode(ts.EmitHint.Unspecified, node.body, tree)
    row.body = createHash('sha256').update(body).digest('hex')
  }
  return row
}

function countBranch(ts, node, row) {
  if (!(ts.isIfStatement(node) || ts.isConditionalExpression(node) || ts.isCaseClause(node) ||
        ts.isIterationStatement(node, false) || ts.isCatchClause(node))) return
  row.branches++
  let depth = 0
  while (node && (ts.isIfStatement(node) || ts.isConditionalExpression(node))) {
    depth++
    node = node.elseStatement || node.whenFalse
  }
  row.chain = Math.max(row.chain, depth)
}

function reference(ts, node) {
  if (ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) {
    if (!node.moduleSpecifier) return
    const clause = node.importClause
    const names = (clause?.namedBindings || node.exportClause)?.elements
    const typeOnly = node.isTypeOnly || clause?.isTypeOnly ||
      (!clause?.name && names?.length && names.every(item => item.isTypeOnly))
    return { spec: node.moduleSpecifier.text, kind: typeOnly ? 'type' : 'static' }
  }
  if (ts.isImportTypeNode(node) && ts.isLiteralTypeNode(node.argument)) {
    return { spec: node.argument.literal.text, kind: 'type' }
  }
  if (!ts.isCallExpression(node)) return
  const dynamic = node.expression.kind === ts.SyntaxKind.ImportKeyword
  if (!dynamic && !(ts.isIdentifier(node.expression) && node.expression.text === 'require')) return
  const [arg] = node.arguments
  const spec = arg && ts.isStringLiteralLike(arg) ? arg.text : null
  return { spec, kind: dynamic ? 'dynamic' : 'static' }
}

function packageName(spec) {
  if (!spec || isBuiltin(spec) || /^[.#/]|^[a-z]+:/i.test(spec)) return
  return spec.split(/[?#]/)[0].split('/').slice(0, spec.startsWith('@') ? 2 : 1).join('/')
}

// The Vite plugin reads the early scripts directly before bundling.
function startup(ts, node, row) {
  if (!ts.isVariableDeclaration(node) || node.name.text !== 'startup') return
  let list = node.initializer
  while (list && (ts.isCallExpression(list) || ts.isPropertyAccessExpression(list))) {
    list = list.expression
  }
  if (list && ts.isArrayLiteralExpression(list)) {
    for (const item of list.elements) {
      if (ts.isStringLiteralLike(item)) row.imports.push({ spec: './src/' + item.text + '.js' })
    }
  }
}

function parseScript(ts, id, text, printer) {
  const tree = ts.createSourceFile(id, text, ts.ScriptTarget.Latest, true)
  const line = n => tree.getLineAndCharacterOfPosition(n.getStart(tree)).line + 1
  const diagnostic = tree.parseDiagnostics[0]
  if (diagnostic) {
    const number = tree.getLineAndCharacterOfPosition(diagnostic.start).line + 1
    throw Error(id + ':' + number + ' ' + ts.flattenDiagnosticMessageText(diagnostic.messageText, ' '))
  }
  const row = { functions: [], imports: [] }
  const packages = new Set()
  const module = id.startsWith(source)
  function visit(node, current) {
    if (ts.isFunctionLike(node) && node.body) {
      current = functionRow(ts, node, tree, line(node), printer)
      row.functions.push(current)
    }
    if (current) countBranch(ts, node, current)
    if (id === vite) startup(ts, node, row)
    const edge = reference(ts, node)
    if (edge) {
      const name = edge.kind !== 'type' && packageName(edge.spec)
      if (name) packages.add(name)
      if (module) row.imports.push({ ...edge, line: line(node) })
    }
    ts.forEachChild(node, child => visit(child, current))
  }
  visit(tree)
  row.packages = [...packages].sort()
  return row
}

function resources(id, text) {
  const imports = []
  if (id === supplement) {
    for (const [, file] of text.matchAll(/\b_table\(\s*["']([^"']+\.json)["']\s*\)/g)) {
      imports.push({ spec: './src/' + file })
    }
  } else if (id.endsWith('.css')) {
    const css = text.replace(/\/\*[^]*?\*\//g, '')
    for (const [, spec] of css.matchAll(/(?:@import\s+(?!url\()|url\(\s*)["']?([^"')\s;]+)/gi)) {
      if (/^(?:[a-z]+:|\/|#|url\()/i.test(spec)) continue
      imports.push({ spec: './' + spec })
    }
  }
  return { imports, functions: [] }
}

function analyze(rows, issues) {
  const seen = new Set(), edges = new Map()
  const report = (path, kind, detail, line, severity = 'error') =>
    issues.push({ path, kind, detail, line, severity })
  function visit(id) {
    if (seen.has(id)) return
    seen.add(id)
    const runtime = new Set()
    edges.set(id, runtime)
    for (const { spec, kind, line } of rows[id].imports) {
      if (spec == null) {
        report(id, 'computed-import', 'Resolve dynamic target manually', line, 'review')
        continue
      }
      if (!spec.startsWith('.')) continue
      const target = path.join(path.dirname(id), spec.split(/[?#]/)[0])
      if (!target.startsWith(source) || !Object.hasOwn(rows, target)) {
        report(id, 'unresolved', target, line)
        continue
      }
      if (id.startsWith(source + 'shared/') && !target.startsWith(source + 'shared/')) {
        report(id, 'reverse-dependency', target, line)
      }
      if (kind === 'static') runtime.add(target)
      visit(target)
    }
  }
  const main = source + 'main.tsx'
  if (!rows[main]) report(main, 'missing-entry', 'Expected application entry')
  for (const id of [main, vite, supplement]) if (rows[id]) visit(id)
  const done = new Set(), stack = []
  function cycle(id) {
    if (done.has(id)) return
    const start = stack.indexOf(id)
    if (start >= 0) {
      report(id, 'runtime-cycle', [...stack.slice(start), id].join(' -> '))
      return
    }
    stack.push(id)
    for (const target of edges.get(id)) cycle(target)
    stack.pop()
    done.add(id)
  }
  for (const id of edges.keys()) cycle(id)

  const bodies = new Map()
  for (const [id, row] of Object.entries(rows)) {
    if (!id.startsWith(source)) continue
    if (!seen.has(id)) report(id, 'unreachable', 'No known entry references this file')
    for (const fn of row.functions) {
      if (!fn.body) continue
      const first = bodies.get(fn.body)
      if (first) report(id, 'duplicate-body', fn.name + ' matches ' + first, fn.line, 'review')
      else bodies.set(fn.body, id + ':' + fn.line)
    }
  }
}

function scan(ts, { files, cache = {} }, read = readFileSync) {
  const rows = Object.create(null), issues = []
  const printer = ts.createPrinter({ removeComments: true })
  for (const id of Object.keys(files).sort()) {
    if (!script.test(id) && id !== supplement && !(id.startsWith(source) && asset.test(id))) continue
    const parse = () => script.test(id) ? parseScript(ts, id, read(files[id], 'utf8'), printer)
      : resources(id, id === supplement || id.endsWith('.css') ? read(files[id], 'utf8') : '')
    rows[id] = cache[id] || parse()
  }
  if (Object.keys(rows).some(id => id.startsWith(source))) analyze(rows, issues)
  return { files: rows, issues }
}

module.exports = scan
if (require.main === module) {
  const input = JSON.parse(readFileSync(0, 'utf8'))
  if (!path.isAbsolute(input.typescript)) throw Error('Expected an absolute TypeScript path')
  process.stdout.write(JSON.stringify(scan(require(input.typescript), input)))
}
