import { Eye, EyeOff } from 'lucide-react'
import { useState, type ComponentProps } from 'react'

/** A password field with a button that shows what was typed. */
export default function PasswordInput(props: Omit<ComponentProps<'input'>, 'type' | 'className'>) {
  const [visible, setVisible] = useState(false)
  return (
    <div className="password">
      <input {...props} className="input" type={visible ? 'text' : 'password'} />
      <button
        type="button"
        aria-label={visible ? 'Hide characters' : 'Show characters'}
        onClick={() => setVisible(!visible)}
      >
        {visible ? <EyeOff size={18} aria-hidden /> : <Eye size={18} aria-hidden />}
      </button>
    </div>
  )
}
