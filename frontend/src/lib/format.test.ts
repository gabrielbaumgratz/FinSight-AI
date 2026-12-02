import { money, period, signedPct } from '@/lib/format'

describe('format', () => {
  it('scales money by magnitude and keeps the currency', () => {
    expect(money('1141300000', 'USD')).toBe('USD 1.14 bn')
    expect(money('845200000', 'USD')).toBe('USD 845.2 m')
    expect(money(null)).toBe('—')
  })
  it('signs changes and keeps zero neutral', () => {
    expect(signedPct('-8.00')).toBe('−8.0%')
    expect(signedPct('12.5')).toBe('+12.5%')
    expect(signedPct(0)).toBe('0.0%')
  })
  it('labels periods', () => {
    expect(period(2024, 'FY')).toBe('FY2024')
    expect(period(2025, 'Q2')).toBe('Q2 2025')
    expect(period(null, null)).toBe('—')
  })
})
