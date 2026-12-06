import { describe, expect, it } from 'vitest'
import { countryName, formatDuration, formatUsd, maskContact } from './format'

describe('maskContact', () => {
  it('masks the local part of an e-mail', () => {
    expect(maskContact('info@nordfrakt.example')).toBe('i***@nordfrakt.example')
  })

  it('leaves phones and URLs as they are', () => {
    expect(maskContact('+46 31 000 00 00')).toBe('+46 31 000 00 00')
    expect(maskContact('https://acme.example/contact?from=a@b')).toBe('https://acme.example/contact?from=a@b')
  })
})

describe('formatting', () => {
  it('formats whole dollars', () => {
    expect(formatUsd(3200)).toBe('$3,200')
  })

  it('formats durations', () => {
    expect(formatDuration('2026-12-06T06:00:00Z', '2026-12-06T06:01:12Z')).toBe('1m 12s')
    expect(formatDuration('2026-12-06T06:00:00Z', '2026-12-06T06:00:09Z')).toBe('9s')
  })

  it('names countries and keeps unknown codes', () => {
    expect(countryName('SE')).toBe('Sweden')
    expect(countryName('not-a-code')).toBe('not-a-code')
  })
})
