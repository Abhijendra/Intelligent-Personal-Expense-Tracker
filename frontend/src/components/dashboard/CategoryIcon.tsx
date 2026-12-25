import {
  Baby, Bus, Clapperboard, CircleHelp, Gift, GraduationCap, HeartPulse, House, Landmark, PawPrint, Plane, Plug,
  Receipt, Repeat, Shapes, Shirt, ShoppingBag, Sparkles, TrendingUp, Utensils, type LucideIcon,
} from 'lucide-react'

// Names from config/categories.json. A new category without an icon gets the default one.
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

export default function CategoryIcon({ name }: { name: string }) {
  const Icon = ICONS[name] ?? Shapes
  return (
    <span className="category-icon" aria-hidden>
      <Icon size={18} strokeWidth={1.75} />
    </span>
  )
}
