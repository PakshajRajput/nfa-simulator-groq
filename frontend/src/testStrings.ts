/** Reproducibly generate test words without changing the engine's alphabet semantics. */
export function randomTestStrings(alphabet: string[], count: number, maxLength: number, seed?: number) {
  const actualSeed = seed ?? Math.floor(Math.random() * 0x1_0000_0000)
  let state = actualSeed >>> 0
  const random = () => {
    state = (state + 0x6d2b79f5) | 0
    let value = state
    value = Math.imul(value ^ (value >>> 15), value | 1)
    value ^= value + Math.imul(value ^ (value >>> 7), value | 61)
    return ((value ^ (value >>> 14)) >>> 0) / 0x1_0000_0000
  }
  const strings = Array.from({ length: count }, () => {
    const length = Math.floor(random() * (maxLength + 1))
    return Array.from({ length }, () => alphabet[Math.floor(random() * alphabet.length)] ?? '').join('')
  })
  return { seed: actualSeed, strings }
}
