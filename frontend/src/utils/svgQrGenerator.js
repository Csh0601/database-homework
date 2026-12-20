export const MATRIX_SIZE = 21

const FINDER_ANCHORS = [
  [0, 0],
  [0, MATRIX_SIZE - 7],
  [MATRIX_SIZE - 7, 0],
]

function hashString(input, seedOffset = 0) {
  const str = String(input ?? '').trim() || 'IEEE-CCT-2026-00000000'
  let h = (0x811c9dc5 ^ seedOffset) >>> 0
  for (let i = 0; i < str.length; i += 1) {
    h ^= str.charCodeAt(i)
    h = Math.imul(h, 0x01000193) >>> 0
  }
  h ^= h >>> 16
  h = Math.imul(h, 0x85ebca6b) >>> 0
  h ^= h >>> 13
  h = Math.imul(h, 0xc2b2ae35) >>> 0
  h ^= h >>> 16
  return (h >>> 0) || 0x9e3779b9
}

function createPrng(seed) {
  let state = seed >>> 0
  return () => {
    state = (state + 0x6d2b79f5) >>> 0
    let t = Math.imul(state ^ (state >>> 15), 1 | state)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

function resolveFinderCell(r, c) {
  for (let i = 0; i < FINDER_ANCHORS.length; i += 1) {
    const [top, left] = FINDER_ANCHORS[i]
    const dr = r - top
    const dc = c - left
    if (dr >= 0 && dr < 7 && dc >= 0 && dc < 7) {
      return dr === 0 || dr === 6 || dc === 0 || dc === 6 || (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4)
    }
    if (dr >= -1 && dr <= 7 && dc >= -1 && dc <= 7) return false
  }
  return null
}

export function isCenterBadgeZone(r, c) {
  return r >= 8 && r <= 12 && c >= 8 && c <= 12
}

export function buildMatrixCells(code) {
  const normalized = String(code ?? '').trim().toUpperCase()
  const seedA = hashString(normalized, 0x20240101)
  const seedB = hashString(`${normalized}#IEEE202401`, 0x51a7c3d9)
  const nextRand = createPrng(seedA ^ (seedB >>> 1))

  const matrix = Array.from({ length: MATRIX_SIZE }, () => Array(MATRIX_SIZE).fill(false))

  for (let r = 0; r < MATRIX_SIZE; r += 1) {
    for (let c = 0; c < MATRIX_SIZE; c += 1) {
      const finderVal = resolveFinderCell(r, c)
      if (finderVal !== null) {
        matrix[r][c] = finderVal
        continue
      }
      if (r === 6 && c >= 8 && c <= 12) {
        matrix[r][c] = c % 2 === 0
        continue
      }
      if (c === 6 && r >= 8 && r <= 12) {
        matrix[r][c] = r % 2 === 0
        continue
      }
      if (r === 13 && c === 8) {
        matrix[r][c] = true
        continue
      }
      if (isCenterBadgeZone(r, c)) {
        matrix[r][c] = false
        continue
      }
      const rawBit = nextRand() < 0.51
      const maskBit = (r + c) % 3 === 0 && ((seedB >>> ((r + c) % 16)) & 1) === 1
      matrix[r][c] = rawBit !== maskBit
    }
  }

  return matrix
}
