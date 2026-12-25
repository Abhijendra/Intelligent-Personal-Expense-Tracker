export const BAR_COLOR = '#1a472a'
const MISC_COLOR = '#9e9e9e'
const CATEGORY_COLORS = [
  '#1a472a', '#c17f24', '#5b7fa6', '#8b5e83', '#4f9d82',
  '#b5543c', '#7a8f3a', '#3f6f9e', '#d1a13b', '#6b5b95',
]

export function categoryColor(index: number, isMisc: boolean): string {
  return isMisc ? MISC_COLOR : CATEGORY_COLORS[index % CATEGORY_COLORS.length]
}

export function formatRupees(value: number | string | null): string {
  return '₹' + Number(value).toLocaleString('en-IN', { maximumFractionDigits: 0 })
}
