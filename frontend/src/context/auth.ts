import { createContext, useContext } from 'react'
import type { User } from '../api/types'

export interface Auth {
  /** undefined while we are still asking the server who is signed in */
  user: User | null | undefined
  signIn: (email: string, password: string) => Promise<void>
  /** Creates the account and signs in to it */
  signUp: (name: string, email: string, password: string) => Promise<void>
  signOut: () => Promise<void>
}

export const AuthContext = createContext<Auth | null>(null)

export function useAuth(): Auth {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('useAuth must be used inside AuthProvider')
  return auth
}
