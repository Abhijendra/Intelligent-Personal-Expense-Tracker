import { useEffect, useState, type ReactNode } from 'react'
import * as api from '../api/client'
import type { User } from '../api/types'
import { AuthContext } from './auth'

export default function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null | undefined>(undefined)

  useEffect(() => {
    api.onUnauthorized(() => setUser(null))
    api.getMe().then(setUser, () => setUser(null))
  }, [])

  async function signIn(email: string, password: string) {
    setUser(await api.login(email, password))
  }

  async function signUp(name: string, email: string, password: string) {
    setUser(await api.signup(name, email, password))
  }

  async function signOut() {
    await api.logout()
    // A full page load drops all of the user's data from memory
    window.location.assign('/')
  }

  return <AuthContext value={{ user, signIn, signUp, signOut }}>{children}</AuthContext>
}
