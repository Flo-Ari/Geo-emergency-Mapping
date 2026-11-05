import type { MapFeature } from './types/spatial'
export function featureAttributes(feature: MapFeature): Record<string, unknown> {
  return { ...feature.properties, id: feature.id, geometry_type: feature.geometry.type, ...(feature.geometry.type==='Point'?{longitude:feature.geometry.coordinates[0],latitude:feature.geometry.coordinates[1]}:{}) }
}
type Predicate = (row: Record<string, unknown>) => boolean
interface Token { kind: 'field' | 'literal' | 'word' | 'symbol'; value: string | number | null }
/** A small SQL-style expression language. Never evaluates JavaScript or sends SQL. */
export function compileExpression(source: string, fields: string[]): Predicate {
  if (!source.trim()) return () => true
  if (source.length > 1000) throw new Error('表达式不能超过 1000 字符。')
  const tokens: Token[] = []
  const pattern = /\s+|"(?:[^"]|"")*"|'(?:[^']|'')*'|(?:>=|<=|!=|<>|=|>|<|\(|\)|,)|-?\d+(?:\.\d+)?|[\p{L}_][\p{L}\p{N}_]*/uy
  let index = 0
  while (index < source.length) {
    pattern.lastIndex = index
    const match = pattern.exec(source)
    if (!match) throw new Error(`无法识别第 ${index + 1} 个字符。`)
    index = pattern.lastIndex
    const raw = match[0]
    if (/^\s/.test(raw)) continue
    if (tokens.length >= 256) throw new Error('表达式过于复杂。')
    if (raw.startsWith('"')) tokens.push({ kind: 'field', value: raw.slice(1, -1).replaceAll('""', '"') })
    else if (raw.startsWith("'")) tokens.push({ kind: 'literal', value: raw.slice(1, -1).replaceAll("''", "'") })
    else if (/^-?\d/.test(raw)) tokens.push({ kind: 'literal', value: Number(raw) })
    else tokens.push({ kind: /^[\p{L}_]/u.test(raw) ? 'word' : 'symbol', value: raw })
  }
  let cursor = 0, depth = 0
  const peek = (word: string) => String(tokens[cursor]?.value).toUpperCase() === word && tokens[cursor]?.kind !== 'literal' && tokens[cursor]?.kind !== 'field'
  function take(word: string) { if (peek(word)) { cursor++; return true } return false }
  function need(word: string) { if (!take(word)) throw new Error(`此处需要 ${word}。`) }
  function literal(): unknown {
    const token = tokens[cursor++]
    if (token?.kind === 'literal') return token.value
    if (token?.kind === 'word' && String(token.value).toUpperCase() === 'NULL') return null
    throw new Error('请使用数字、单引号文本或 NULL 作为比较值。')
  }
  function atom(): Predicate {
    if (++depth > 32) throw new Error('表达式嵌套过深。')
    let predicate: Predicate
    if (take('(')) { predicate = or(); need(')') }
    else if (take('NOT')) { const child = atom(); predicate = row => !child(row) }
    else {
      const field = tokens[cursor++]
      if (!field || !['field', 'word'].includes(field.kind) || !fields.includes(String(field.value))) throw new Error(`未知字段：${field?.value ?? '空'}。`)
      const name = String(field.value)
      if (take('IS')) { const negate = take('NOT'); need('NULL'); predicate = row => negate ? row[name] != null : row[name] == null }
      else {
        const negate = take('NOT')
        if (take('IN')) {
          need('('); const values = [literal()]; while (take(',')) values.push(literal()); need(')')
          predicate = row => row[name] != null && (negate ? !values.includes(row[name]) : values.includes(row[name]))
        } else if (take('LIKE') || take('ILIKE')) {
          const insensitive = String(tokens[cursor - 1]?.value).toUpperCase() === 'ILIKE'
          const value = literal(); if (typeof value !== 'string') throw new Error('LIKE 后需要单引号文本。')
          predicate = row => row[name] != null && (negate !== like(String(row[name]), value, insensitive))
        } else {
          if (negate) throw new Error('NOT 后需要 IN 或 LIKE。')
          const operator = tokens[cursor++]?.value
          if (!['=', '!=', '<>', '>', '<', '>=', '<='].includes(String(operator))) throw new Error('请选择比较运算符 =、!=、>、<、>=、<=、LIKE 或 IN。')
          const value = literal()
          predicate = row => {
            const actual = row[name]
            if (actual == null || value == null) return false
            if (operator === '=') return actual === value
            if (operator === '!=' || operator === '<>') return actual !== value
            if (typeof actual !== typeof value || !['number', 'string'].includes(typeof actual)) return false
            const left = actual as number, right = value as number
            return operator === '>' ? left > right : operator === '<' ? left < right : operator === '>=' ? left >= right : left <= right
          }
        }
      }
    }
    depth--; return predicate
  }
  function and(): Predicate { let left = atom(); while (take('AND')) { const a = left, b = atom(); left = row => a(row) && b(row) } return left }
  function or(): Predicate { let left = and(); while (take('OR')) { const a = left, b = and(); left = row => a(row) || b(row) } return left }
  const result = or()
  if (cursor !== tokens.length) throw new Error(`多余的内容：${tokens[cursor]?.value}。`)
  return result
}
function like(value: string, pattern: string, insensitive: boolean) {
  if (insensitive) { value = value.toLocaleLowerCase(); pattern = pattern.toLocaleLowerCase() }
  let i = 0, p = 0, star = -1, retry = 0
  while (i < value.length) {
    if (p < pattern.length && pattern[p] !== '%' && (pattern[p] === '_' || pattern[p] === value[i])) { i++; p++ }
    else if (pattern[p] === '%') { star = p++; retry = i }
    else if (star >= 0) { p = star + 1; i = ++retry }
    else return false
  }
  while (pattern[p] === '%') p++
  return p === pattern.length
}
