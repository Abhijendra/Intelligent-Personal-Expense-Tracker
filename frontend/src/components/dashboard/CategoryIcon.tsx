import {
  Baby, Bus, Clapperboard, CircleHelp, Gift, GraduationCap, HeartPulse, House, Landmark, PawPrint, Plane, Plug,
  Receipt, Repeat, Shapes, Shirt, ShoppingBag, Sparkles, TrendingUp, Utensils, type LucideIcon,
} from 'lucide-react'
import { categoryTone, toneClass } from '../../lib/tones'

// Names from config/categories.json. Categories users add or rename get the default one.
const ICONS: Record<string, LucideIcon> = {
  food: Utensils,
  transport: Bus,
  travel: Plane,
  utilities: Plug,
  health: HeartPulse,
  education: GraduationCap,
  family_kids: Baby,
  entertainment: Clapperboard,
  shopping: ShoppingBag,
  subscriptions: Repeat,
  'personal-care': Sparkles,
  gifts: Gift,
  'finance-fees': Landmark,
  home: House,
  pet: PawPrint,
  taxes: Receipt,
  investments: TrendingUp,
  clothing: Shirt,
  Uncategorised: CircleHelp,
}

interface Props {
  name: string
  plain?: boolean // grey, for money coming in
}

export default function CategoryIcon({ name, plain = false }: Props) {
  const Icon = ICONS[name] ?? Shapes
  return (
    <span className={`category-icon ${toneClass(plain ? 'grey' : categoryTone(name))}`} aria-hidden>
      <Icon size={18} strokeWidth={1.75} />
    </span>
  )
}
