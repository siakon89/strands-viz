import { describe, expect, it } from 'vitest'
import { layoutNodes } from './layout'

describe('layoutNodes', () => {
  it('puts a pipeline left to right', () => {
    const p = layoutNodes(['a', 'b', 'c'], [{ source: 'a', target: 'b' }, { source: 'b', target: 'c' }])
    expect(p.a.x).toBeLessThan(p.b.x)
    expect(p.b.x).toBeLessThan(p.c.x)
  })

  it('does not hang or lose nodes on cycles and self-loops', () => {
    const p = layoutNodes(['a', 'b'], [
      { source: 'a', target: 'b' },
      { source: 'b', target: 'a' },
      { source: 'a', target: 'a' },
    ])
    expect(Object.keys(p)).toEqual(['a', 'b'])
    expect(Number.isFinite(p.a.x) && Number.isFinite(p.b.y)).toBe(true)
  })

  it('lays out nodes that have no edges', () => {
    expect(Object.keys(layoutNodes(['a', 'b'], []))).toEqual(['a', 'b'])
  })
})
