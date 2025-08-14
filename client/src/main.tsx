import { StrictMode, lazy, Suspense } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import AuthCallback from './components/auth/AuthCallback.tsx'
import { BrowserRouter, Routes, Route } from 'react-router'
import DashboardPage from './pages/dashboard/DashboardPage.tsx'
import DashboardLayout from './pages/dashboard/DashboardLayout.tsx'
import { Provider } from 'react-redux'
import { store } from './store'
import RequireAuth from './components/auth/RequireAuth'
import RequireAdmin from '@/pages/admin/RequireAdmin'

const AdminUsersPage = lazy(() => import('@/pages/admin/AdminUsersPage'))
const AdminProjectsPage = lazy(() => import('@/pages/admin/AdminProjectsPage'))
const AdminSettingsPage = lazy(() => import('@/pages/admin/AdminSettingsPage'))

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Provider store={store}>
      <Suspense fallback={<div>Loading...</div>}>
        <BrowserRouter>
        <Routes>
          <Route path="/" element={<App />} />
          <Route path="/auth/callback" element={<AuthCallback />} />
          <Route path="/dashboard" element={<RequireAuth><DashboardLayout /></RequireAuth>}>
            <Route index element={<DashboardPage />} />
            <Route path="settings" element={<div>Settings</div>} />
            <Route path="admin/projects" element={<RequireAdmin><AdminProjectsPage /></RequireAdmin>} />
              <Route path="admin/users" element={<RequireAdmin><AdminUsersPage /></RequireAdmin>} />
             <Route path="admin/settings" element={<RequireAdmin><AdminSettingsPage /></RequireAdmin>} />
            </Route>
          </Routes>
        </BrowserRouter>
      </Suspense>
    </Provider>
  </StrictMode>
)
