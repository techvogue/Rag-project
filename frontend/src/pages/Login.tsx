import { useNavigate } from 'react-router-dom'
import { useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { api, errorMessage } from '../lib/api'
import { ArrowRight } from 'lucide-react'
import { AuthLayout } from '../components/AuthLayout'

const Login = () => {
  const navigate = useNavigate()
  const { setUser } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleLogin = async (e?: React.FormEvent) => {
    if (e) e.preventDefault()
    setError('')
    setLoading(true)

    try {
      const response = await api.post(`/login`, { email, password })
      setUser(response.data.user)
      navigate('/')
    } catch (err) {
      setError(errorMessage(err, 'Login failed. Please try again.'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout>
          <div className="text-center space-y-3">
            <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight">Welcome back</h1>
            <p className="text-gray-500 dark:text-zinc-400 text-[15px]">Log in to your account to continue</p>
          </div>

          {error && (
            <div className="p-4 text-[14px] text-red-700 dark:text-red-400 bg-red-50 dark:bg-red-950/30 border border-red-100 dark:border-red-900/50 rounded-xl font-medium">
              {error}
            </div>
          )}

          <form onSubmit={handleLogin} className="space-y-5">
            <div className="space-y-5">
              <div>
                <label className="block text-[14px] font-medium text-gray-700 dark:text-zinc-300 mb-2">Email address</label>
                <input
                  type="email"
                  placeholder="name@example.com"
                  className="w-full h-12 px-4 bg-white dark:bg-black border border-gray-300 dark:border-zinc-700 rounded-xl text-[15px] focus:outline-none focus:ring-1 focus:ring-black focus:border-black dark:focus:ring-white dark:focus:border-white transition-colors dark:placeholder-zinc-500"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>
              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="block text-[14px] font-medium text-gray-700 dark:text-zinc-300">Password</label>
                  <button
                    type="button"
                    onClick={() => navigate('/forgot-password')}
                    className="text-[14px] text-gray-500 dark:text-zinc-400 hover:text-black dark:hover:text-white hover:underline"
                  >
                    Forgot password?
                  </button>
                </div>
                <input
                  type="password"
                  placeholder="••••••••"
                  className="w-full h-12 px-4 bg-white dark:bg-black border border-gray-300 dark:border-zinc-700 rounded-xl text-[15px] focus:outline-none focus:ring-1 focus:ring-black focus:border-black dark:focus:ring-white dark:focus:border-white transition-colors dark:placeholder-zinc-500"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading || !email || !password}
              className="w-full flex items-center justify-center space-x-2 bg-black dark:bg-white text-white dark:text-black h-12 rounded-xl text-[15px] font-medium hover:bg-gray-800 dark:hover:bg-gray-200 disabled:opacity-50 disabled:cursor-not-allowed transition-colors mt-2"
            >
              <span>{loading ? 'Logging in...' : 'Log in'}</span>
              {!loading && <ArrowRight className="w-5 h-5" />}
            </button>
          </form>

          <div className="text-center text-[15px] text-gray-500 dark:text-zinc-400 pt-2">
            Don't have an account?{' '}
            <button
              onClick={() => navigate('/signup')}
              className="text-black dark:text-white font-medium hover:underline focus:outline-none"
            >
              Sign up
            </button>
          </div>
    </AuthLayout>
  )
}

export default Login
