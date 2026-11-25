import { describe, expect, it } from 'vitest'
import { compileExpression } from '../../../frontend/src/expression'
const fields = ['id', 'name', 'category', '备注']
const run = (source: string, row: Record<string, unknown>) => compileExpression(source, fields)(row)
describe('attribute expressions', () => {
  it('supports field names, Unicode, numbers and AND/OR precedence', () => {
    expect(run('"category" = \'医院\' AND id >= 2 OR "备注" = \'测试\'', { id: 3, category: '医院' })).toBe(true)
    expect(run('(category = \'医院\' OR category = \'学校\') AND id < 3', { id: 4, category: '学校' })).toBe(false)
  })
  it('supports string wildcards, escaped quotes and case insensitive matching', () => {
    expect(run("name ILIKE 'a_%'", { name: 'Abc' })).toBe(true)
    expect(run("name LIKE '%'", { name: '%abc' })).toBe(true)
    expect(run("name = 'O''Brien'", { name: "O'Brien" })).toBe(true)
    expect(run("name NOT LIKE '%医院%'", { name: '学校' })).toBe(true)
  })
  it('supports set membership, negation and null checks', () => {
    expect(run('id IN (1, 3, 5)', { id: 3 })).toBe(true)
    expect(run('NOT (id = 1) AND category IS NOT NULL', { id: 2, category: '医院' })).toBe(true)
    expect(run('"备注" IS NULL', {})).toBe(true)
    expect(run('category = NULL', { category: null })).toBe(false)
  })
  it('rejects invalid expressions and code rather than executing them', () => {
    for (const source of ['unknown = 3', 'id === 1', 'id = 1; alert(1)', "name = 'broken", 'id IN ()', '('.repeat(40) + 'id = 1' + ')'.repeat(40)]) expect(() => compileExpression(source, fields)).toThrow()
    expect(compileExpression('', fields)({})).toBe(true)
  })
})
