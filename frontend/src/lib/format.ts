// Turns raw values into the text people read.

const WHOLE = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 })
const EXACT = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })

export const formatMoney = (value: number) => WHOLE.format(value)
export const formatMoneyExact = (value: number) => EXACT.format(value)

/** Short amounts for chart axes: ₹950, ₹12K, ₹1.5L, ₹2Cr */
export function formatMoneyShort(value: number): string {
  const units: [number, string][] = [
    [1e7, 'Cr'],
    [1e5, 'L'],
    [1e3, 'K'],
  ]
  const unit = units.find(([size]) => value >= size)
  if (!unit) return `₹${Math.round(value)}`
  return `₹${Number((value / unit[0]).toFixed(1))}${unit[1]}`
}

export const plural = (count: number, word: string) =>
  `${count.toLocaleString('en-IN')} ${word}${count === 1 ? '' : 's'}`

/** What sorting again did: "9 payments changed category." */
export const sortedMessage = (updated: number) =>
  updated === 0 ? 'No payments changed category.' : `${plural(updated, 'payment')} changed category.`

const CATEGORY_LABELS: Record<string, string> = {
  family_kids: 'Family & kids',
  'finance-fees': 'Bank fees',
  Miscellaneous: 'Miscellaneous',
}

/** "personal-care" → "Personal care" */
export function categoryLabel(name: string): string {
  if (CATEGORY_LABELS[name]) return CATEGORY_LABELS[name]
  const words = name.replace(/[-_]/g, ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}

const ABBREVIATIONS = new Set(['ATM', 'EMI', 'UPI', 'NEFT', 'IMPS', 'SBI', 'LIC', 'ICICI', 'IDFC', 'IRCTC'])

/** Banks print names in capitals. "AMIT KUMAR" → "Amit Kumar"; abbreviations like HDFC stay. */
export function payeeName(name: string): string {
  if (!name.trim()) return 'Unknown'
  if (name !== name.toUpperCase()) return name
  return name.replace(/[A-Z]{3,}/g, (word) => {
    const isAbbreviation = ABBREVIATIONS.has(word) || !/[AEIOUY]/.test(word)
    return isAbbreviation ? word : word.charAt(0) + word.slice(1).toLowerCase()
  })
}
