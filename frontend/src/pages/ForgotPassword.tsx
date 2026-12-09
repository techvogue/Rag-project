import { useState } from 'react'
import { Link } from 'react-router-dom'
import { AuthLayout } from '../components/AuthLayout'
import { api, errorMessage } from '../lib/api'
import { buttonClass, errorClass, inputClass, noticeClass } from '../lib/authForm'

const ForgotPassword = () => {
  const [email, setEmail] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [sent, setSent] = useState('')

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const response = await api.post('/forgot-password', { email })
      setSent(response.data.message)
    } catch (err) {
      setError(errorMessage(err, 'Something went wrong. Please try again.'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout>
      <div className="text-center space-y-3">
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight">Forgot your password?</h1>
        <p className="text-gray-500 dark:text-zinc-400 text-[15px]">
          Enter your email and we'll send you a link to choose a new one.
        </p>
      </div>

      {error && <div className={errorClass}>{error}</div>}
      {sent ? (
        <div className={noticeClass}>{sent} The link works for 30 minutes. Check your spam folder too.</div>
      ) : (
        <form onSubmit={submit} className="space-y-5">
          <div>
            <label className="block text-[14px] font-medium text-gray-700 dark:text-zinc-300 mb-2">Email address</label>
            <input
              type="email"
              placeholder="name@example.com"
              className={inputClass}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
          <button type="submit" disabled={loading || !email} className={buttonClass}>
            {loading ? 'Sending...' : 'Send reset link'}
          </button>
        </form>
      )}

      <p className="text-center text-[14px] text-gray-500 dark:text-zinc-400">
        Passwords of confidential documents are separate and cannot be reset.
      </p>
      <div className="text-center text-[15px]">
        <Link to="/login" className="text-black dark:text-white font-medium hover:underline">Back to log in</Link>
      </div>
    </AuthLayout>
  )
}

export default ForgotPassword
