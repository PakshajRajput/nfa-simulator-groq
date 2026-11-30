import { describe, expect, it } from 'vitest'
import { randomTestStrings } from './testStrings'

describe('random NFA test strings', () => {
  it('repeats the same batch for a seed and stays within the configured length', () => {
    const first = randomTestStrings(['0', '1'], 40, 8, 1729)
    expect(randomTestStrings(['0', '1'], 40, 8, 1729)).toEqual(first)
    expect(first.strings).toHaveLength(40)
    expect(first.strings.every(word => word.length <= 8 && [...word].every(symbol => ['0', '1'].includes(symbol)))).toBe(true)
  })

  it('handles an empty alphabet using the empty string', () => {
    expect(randomTestStrings([], 3, 4, 7).strings).toEqual(['', '', ''])
  })
})
