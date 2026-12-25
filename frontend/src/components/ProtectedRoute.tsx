import { Navigate, Outlet } from 'react-router'
import { useAuth } from '../context/auth'

/** Shows its child pages only to signed-in users. */
export default function ProtectedRoute() {
  const { user } = useAuth()
  if (user === undefined) return null
  return user ? <Outlet /> : <Navigate to="/login" replace />
}
