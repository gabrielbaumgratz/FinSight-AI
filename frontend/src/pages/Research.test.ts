import { withChips } from '@/pages/Research'

describe('withChips', () => {
  it('links only validated markers', () => {
    const out = withChips('Revenue fell [S1][S9].', new Set(['S1']))
    expect(out).toBe('Revenue fell [S1](#cite-S1)[S9].')
  })
})
