import { UNCATEGORISED } from './insights'

export type Tone = 'indigo' | 'coral' | 'teal' | 'amber' | 'plum' | 'sky' | 'green' | 'grey'

const CATEGORY_TONES: Tone[] = ['indigo', 'coral', 'teal', 'amber', 'plum', 'sky']

// Names from config/categories.json, spread so the ones people use most look different
const KNOWN: Record<string, Tone> = {
  food: 'coral',
  home: 'indigo',
  shopping: 'amber',
  transport: 'teal',
  entertainment: 'plum',
  health: 'sky',
  travel: 'sky',
  utilities: 'amber',
  education: 'indigo',
  family_kids: 'coral',
  subscriptions: 'indigo',
  'personal-care': 'plum',
  gifts: 'coral',
  'finance-fees': 'teal',
  pet: 'amber',
  taxes: 'plum',
  investments: 'teal',
  clothing: 'sky',
  [UNCATEGORISED]: 'grey',
}

/** A category's colour. It depends only on the name, so it is the same on every page. */
export function categoryTone(name: string): Tone {
  if (Object.hasOwn(KNOWN, name)) return KNOWN[name]
  const letters = [...name].reduce((total, letter) => total + letter.codePointAt(0)!, 0)
  return CATEGORY_TONES[letters % CATEGORY_TONES.length]
}

/** The class that sets --tone, --tone-soft and --tone-ink (see style.css). */
export const toneClass = (tone: Tone) => `tone-${tone}`
