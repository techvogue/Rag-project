import { Link, useNavigate } from 'react-router-dom'
import { useState } from 'react'
import { api, errorMessage } from '../lib/api'
import { useAuth } from '../context/AuthContext'
import { ArrowRight } from 'lucide-react'
import { AuthLayout } from '../components/AuthLayout'

const Signup = () => {
  const navigate = useNavigate()
  const { setUser } = useAuth()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSignup = async (e?: React.FormEvent) => {
    if (e) e.preventDefault()
    setError(null)
    setLoading(true)

    try {
      const response = await api.post(`/signup`, { name, email, password })
      setUser(response.data.user)
      navigate('/')
    } catch (err) {
      setError(errorMessage(err, 'Signup failed. Please try again.'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout>
          <div className="text-center space-y-3">
            <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight">Create an account</h1>
            <p className="text-gray-500 dark:text-zinc-400 text-[15px]">Sign up to get started</p>
          </div>

          {error && (
            <div className="p-4 text-[14px] text-red-700 dark:text-red-400 bg-red-50 dark:bg-red-950/30 border border-red-100 dark:border-red-900/50 rounded-xl font-medium">
              {error}
            </div>
          )}

          <form onSubmit={handleSignup} className="space-y-5">
            <div className="space-y-5">
              <div>
                <label className="block text-[14px] font-medium text-gray-700 dark:text-zinc-300 mb-2">Full name</label>
                <input
                  type="text"
                  placeholder="John Doe"
                  className="w-full h-12 px-4 bg-white dark:bg-black border border-gray-300 dark:border-zinc-700 rounded-xl text-[15px] focus:outline-none focus:ring-1 focus:ring-black focus:border-black dark:focus:ring-white dark:focus:border-white transition-colors dark:placeholder-zinc-500"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                />
              </div>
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
                <label className="block text-[14px] font-medium text-gray-700 dark:text-zinc-300 mb-2">Password</label>
                <input
                  type="password"
                  placeholder="••••••••"
                  className="w-full h-12 px-4 bg-white dark:bg-black border border-gray-300 dark:border-zinc-700 rounded-xl text-[15px] focus:outline-none focus:ring-1 focus:ring-black focus:border-black dark:focus:ring-white dark:focus:border-white transition-colors dark:placeholder-zinc-500"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  minLength={8}
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading || !email || !password || !name}
              className="w-full flex items-center justify-center space-x-2 bg-black dark:bg-white text-white dark:text-black h-12 rounded-xl text-[15px] font-medium hover:bg-gray-800 dark:hover:bg-gray-200 disabled:opacity-50 disabled:cursor-not-allowed transition-colors mt-2"
            >
              <span>{loading ? 'Creating account...' : 'Create account'}</span>
              {!loading && <ArrowRight className="w-5 h-5" />}
            </button>
          </form>

          <p className="text-center text-[13px] text-gray-500 dark:text-zinc-400">
            By signing up you accept how we handle data, described in <Link to="/privacy" className="underline">Privacy</Link>.
          </p>

          <div className="text-center text-[15px] text-gray-500 dark:text-zinc-400 pt-2">
            Already have an account?{' '}
            <button
              onClick={() => navigate('/login')}
              className="text-black dark:text-white font-medium hover:underline focus:outline-none"
            >
              Log in
            </button>
          </div>
    </AuthLayout>
  )
}

export default Signup
