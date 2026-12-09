import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { toast } from 'react-toastify'
import { AuthLayout } from '../components/AuthLayout'
import { useAuth } from '../context/AuthContext'
import { api, errorMessage } from '../lib/api'
import { buttonClass, errorClass, inputClass, clearTokenFromUrl, readTokenFromUrl } from '../lib/authForm'

const ResetPassword = () => {
  const navigate = useNavigate()
  const { setUser } = useAuth()
  const [token] = useState(readTokenFromUrl)
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(token ? '' : 'This link is incomplete. Please use the link from the email.')

  useEffect(clearTokenFromUrl, [])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (password !== confirm) {
      setError('The passwords do not match.')
      return
    }
    setError('')
    setLoading(true)
    try {
      const response = await api.post('/reset-password', { token, password })
      // Every session has ended, including this one
      setUser(null)
      toast.success(response.data.message)
      navigate('/login')
    } catch (err) {
      setError(errorMessage(err, 'Could not change the password. Please try again.'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout>
      <div className="text-center space-y-3">
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight">Choose a new password</h1>
        <p className="text-gray-500 dark:text-zinc-400 text-[15px]">
          You'll be logged out everywhere and can log in with the new password.
        </p>
      </div>

      {error && <div className={errorClass}>{error}</div>}
      <form onSubmit={submit} className="space-y-5">
        <div>
          <label className="block text-[14px] font-medium text-gray-700 dark:text-zinc-300 mb-2">New password</label>
          <input
            type="password"
            autoComplete="new-password"
            minLength={8}
            maxLength={128}
            className={inputClass}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </div>
        <div>
          <label className="block text-[14px] font-medium text-gray-700 dark:text-zinc-300 mb-2">Repeat new password</label>
          <input
            type="password"
            autoComplete="new-password"
            minLength={8}
            maxLength={128}
            className={inputClass}
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            required
          />
        </div>
        <button type="submit" disabled={loading || !token || password.length < 8} className={buttonClass}>
          {loading ? 'Saving...' : 'Change password'}
        </button>
      </form>

      <div className="text-center text-[15px]">
        <Link to="/forgot-password" className="text-black dark:text-white font-medium hover:underline">
          Request a new link
        </Link>
      </div>
    </AuthLayout>
  )
}

export default ResetPassword
