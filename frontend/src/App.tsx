import '@fontsource-variable/geist'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import AppShell from './components/AppShell'
import ProtectedRoute from './components/ProtectedRoute'
import AuthProvider from './context/AuthProvider'
import ToastProvider from './context/ToastProvider'
import Categories from './pages/Categories'
import Landing from './pages/Landing'
import Login from './pages/Login'
import NotFound from './pages/NotFound'
import Overview from './pages/Overview'
import Signup from './pages/Signup'
import Statements from './pages/Statements'
import Transactions from './pages/Transactions'
import './styles/style.css'
import './styles/landing.css'
import './styles/dashboard.css'

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <Routes>
            <Route index element={<Landing />} />
            <Route path="login" element={<Login />} />
            <Route path="signup" element={<Signup />} />
            <Route element={<ProtectedRoute />}>
              <Route element={<AppShell />}>
                <Route path="overview" element={<Overview />} />
                <Route path="transactions" element={<Transactions />} />
                <Route path="categories" element={<Categories />} />
                <Route path="statements" element={<Statements />} />
              </Route>
              {/* The dashboard's old address */}
              <Route path="profile" element={<Navigate to="/overview" replace />} />
            </Route>
            <Route path="*" element={<NotFound />} />
          </Routes>
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  )
}
