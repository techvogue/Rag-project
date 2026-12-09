import { useState } from 'react'
import { toast } from 'react-toastify'
import { useAuth } from '../context/AuthContext'
import { api, errorMessage } from '../lib/api'

// Shown until the user confirms their email; uploads need a confirmed address
export const VerifyEmailBanner = () => {
  const { user } = useAuth()
  const [sending, setSending] = useState(false)

  if (!user || user.email_verified !== false) return null

  const resend = async () => {
    setSending(true)
    try {
      const response = await api.post('/resend-verification')
      toast.success(response.data.message)
    } catch (err) {
      toast.error(errorMessage(err, 'Could not send the email. Please try again later.'))
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="px-4 py-2.5 text-[14px] bg-amber-50 dark:bg-amber-950/30 border-b border-amber-200 dark:border-amber-900/50 text-amber-900 dark:text-amber-300 flex flex-wrap items-center justify-center gap-x-3 gap-y-1">
      <span>Please confirm your email address ({user.email}) to upload documents.</span>
      <button onClick={resend} disabled={sending} className="font-medium underline disabled:opacity-50">
        {sending ? 'Sending...' : 'Resend email'}
      </button>
    </div>
  )
}
