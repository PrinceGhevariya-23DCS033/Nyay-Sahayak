import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuthStore } from '@/store/auth'
import LandingPage from '@/pages/landing/LandingPage'
import Login from '@/pages/auth/Login'
import Signup from '@/pages/auth/Signup'
import Home from '@/pages/app/Home'
import Upload from '@/pages/app/Upload'
import Documents from '@/pages/app/Documents'
import DocumentDetail from '@/pages/app/DocumentDetail'
import HumanReview from '@/pages/app/HumanReview'
import Reports from '@/pages/app/Reports'
import Settings from '@/pages/app/Settings'
import LegalGuidance from '@/pages/app/LegalGuidance'
import DocumentChat from '@/pages/app/DocumentChat'
import LegalSearch from '@/pages/app/LegalSearch'
import LegalDocuments from '@/pages/app/LegalDocuments'
import AppShell from '@/components/layout/AppShell'

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const token = useAuthStore((s) => s.token)
  return token ? <AppShell>{children}</AppShell> : <Navigate to="/login" />
}

export default function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<Login />} />
      <Route path="/signup" element={<Signup />} />
      <Route path="/app" element={<ProtectedRoute><Home /></ProtectedRoute>} />
      <Route path="/app/upload" element={<ProtectedRoute><Upload /></ProtectedRoute>} />
      <Route path="/app/documents" element={<ProtectedRoute><Documents /></ProtectedRoute>} />
      <Route path="/app/documents/:id/chat" element={<ProtectedRoute><DocumentChat /></ProtectedRoute>} />
      <Route path="/app/documents/:id/*" element={<ProtectedRoute><DocumentDetail /></ProtectedRoute>} />
      <Route path="/app/human-review" element={<ProtectedRoute><HumanReview /></ProtectedRoute>} />
      <Route path="/app/reports" element={<ProtectedRoute><Reports /></ProtectedRoute>} />
      <Route path="/app/settings" element={<ProtectedRoute><Settings /></ProtectedRoute>} />
      <Route path="/app/legal-guidance" element={<ProtectedRoute><LegalGuidance /></ProtectedRoute>} />
      <Route path="/app/legal-search" element={<ProtectedRoute><LegalSearch /></ProtectedRoute>} />
      <Route path="/app/legal-documents" element={<ProtectedRoute><LegalDocuments /></ProtectedRoute>} />
    </Routes>
  )
}