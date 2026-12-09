import './index.css'
import { lazy, Suspense } from 'react'
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom'
import { ToastContainer } from 'react-toastify'
import 'react-toastify/dist/ReactToastify.css'

import { ThemeProvider } from './context/ThemeContext'
import ProtectedRoute from './components/ProtectedRoute'
import Layout from './components/Layout'
import Spinner from './components/Spinner'
import { AuthProvider } from './context/AuthContext'
import { ErrorBoundary } from './components/ErrorBoundary'

const Login = lazy(() => import('./pages/Login'))
const Signup = lazy(() => import('./pages/Signup'))
const GetStarted = lazy(() => import('./pages/GetStarted'))
const Home = lazy(() => import('./pages/Home'))
const Profile = lazy(() => import('./pages/Profile'))
const MyUploads = lazy(() => import('./pages/MyUploads'))
const Chats = lazy(() => import('./pages/Chats'))
const Logout = lazy(() => import('./pages/Logout'))
const Privacy = lazy(() => import('./pages/Privacy'))
const ForgotPassword = lazy(() => import('./pages/ForgotPassword'))
const ResetPassword = lazy(() => import('./pages/ResetPassword'))
const VerifyEmail = lazy(() => import('./pages/VerifyEmail'))

function App() {
  return (
    <ErrorBoundary>
    <ThemeProvider>
    <AuthProvider>
      <Router>
        <Suspense fallback={<div className="h-screen flex items-center justify-center bg-white dark:bg-black"><Spinner /></div>}>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<Signup />} />
          <Route path="/privacy" element={<Privacy />} />
          <Route path="/getStarted" element={<GetStarted />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password" element={<ResetPassword />} />
          <Route path="/verify-email" element={<VerifyEmail />} />

          <Route element={<ProtectedRoute />}>
            <Route element={<Layout />}>
              <Route path="/" element={<Home />} />
              <Route path="/profile" element={<Profile />} />
              <Route path="/myUploads" element={<MyUploads />} />
              <Route path="/chats/:documentId" element={<Chats />} />
            </Route>
            <Route path="/logout" element={<Logout />} />
          </Route>

          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
        </Suspense>
        
        <ToastContainer 
          position="bottom-right"
          autoClose={3000}
          hideProgressBar={true}
          newestOnTop={true}
          closeOnClick
          rtl={false}
          pauseOnFocusLoss
          draggable
          pauseOnHover
          theme="colored"
          toastClassName={() => "relative flex p-4 min-h-[48px] rounded-xl justify-between overflow-hidden cursor-pointer bg-white dark:bg-zinc-900 text-gray-900 dark:text-white border border-gray-200 dark:border-zinc-800 shadow-lg mb-2 text-[14px] font-medium transition-colors"}
        />
      </Router>
    </AuthProvider>
    </ThemeProvider>
    </ErrorBoundary>
  )
}

export default App
