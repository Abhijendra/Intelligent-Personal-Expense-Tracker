import type { Transaction } from '../api/types'

const SHORT_KEYWORD = 3

/** Same rule as keyword_matches() in app/services/categoriser.py: change both together. */
export function keywordMatches(keyword: string, text: string): boolean {
  const word = keyword.toLowerCase()
  if (word.length > SHORT_KEYWORD) return text.toLowerCase().includes(word)
  // Short keywords only match whole words: "RD" must not match "CARD". A plural "s" is fine.
  const escaped = word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  return new RegExp(`(?<!\\p{L})${escaped}s?(?!\\p{L})`, 'u').test(text.toLowerCase())
}

/** How many payments contain the keyword in their name or note. */
export const countMatches = (keyword: string, transactions: Transaction[]) =>
  transactions.filter(
    (t) => t.is_editable && (keywordMatches(keyword, t.beneficiary) || keywordMatches(keyword, t.txn_note)),
  ).length
