import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { AuthLayout } from '../components/AuthLayout'
import { useAuth } from '../context/AuthContext'
import { api, errorMessage } from '../lib/api'
import { errorClass, noticeClass, clearTokenFromUrl, readTokenFromUrl } from '../lib/authForm'

const VerifyEmail = () => {
  const { user, setUser } = useAuth()
  const [token] = useState(readTokenFromUrl)
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(
    token ? null : { ok: false, text: 'This link is incomplete. Please use the link from the email.' }
  )
  const sent = useRef(false)

  useEffect(clearTokenFromUrl, [])

  useEffect(() => {
    // The link works once, so it must not be sent twice (React runs effects twice in development)
    if (!token || sent.current) return
    sent.current = true
    api.post('/verify-email', { token })
      .then((response) => {
        setResult({ ok: true, text: response.data.message })
        setUser((current) => (current ? { ...current, email_verified: true } : current))
      })
      .catch((err) => setResult({ ok: false, text: errorMessage(err, 'Could not confirm your email.') }))
  }, [token, setUser])

  return (
    <AuthLayout>
      <div className="text-center space-y-3">
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight">Confirm your email</h1>
      </div>
      {!result && <p className="text-center text-gray-500 dark:text-zinc-400">Confirming...</p>}
      {result && <div className={result.ok ? noticeClass : errorClass}>{result.text}</div>}
      {result && !result.ok && (
        <p className="text-center text-[14px] text-gray-500 dark:text-zinc-400">
          Log in and use "Resend email" at the top of the page to get a new link.
        </p>
      )}
      <div className="text-center text-[15px]">
        <Link to={user ? '/' : '/login'} className="text-black dark:text-white font-medium hover:underline">
          {user ? 'Go to InsightFlow' : 'Log in'}
        </Link>
      </div>
    </AuthLayout>
  )
}

export default VerifyEmail
