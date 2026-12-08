import { FormEvent, useState } from 'react'
import { toast } from 'react-toastify'
import { api, errorMessage } from '../lib/api'
import { useAuth } from '../context/AuthContext'

const DeleteAccount = () => {
  const { setUser } = useAuth()
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)

  const handleDelete = async (e: FormEvent) => {
    e.preventDefault()
    if (!window.confirm('Permanently delete your account and all documents?')) return
    setBusy(true)
    try {
      await api.delete('/me', { data: { password } })
      setUser(null)
    } catch (error) {
      toast.error(errorMessage(error, 'Could not delete the account.'))
      setBusy(false)
    }
  }

  return (
    <form onSubmit={handleDelete} className="border border-red-200 dark:border-red-900/50 rounded-2xl p-6 space-y-4">
      <h2 className="font-semibold text-red-700 dark:text-red-400">Delete account</h2>
      <p className="text-[15px] text-gray-500 dark:text-zinc-400">This removes your account, documents and chats. It cannot be undone.</p>
      <div className="flex flex-col sm:flex-row gap-3">
        <input
          type="password"
          aria-label="Current password"
          placeholder="Current password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="flex-1 h-11 px-4 border border-gray-300 dark:border-zinc-700 bg-white dark:bg-black rounded-xl text-[15px]"
          required
        />
        <button disabled={busy || !password} className="h-11 px-5 rounded-xl bg-red-600 text-white text-[15px] font-medium disabled:opacity-50">
          {busy ? 'Deleting...' : 'Delete account'}
        </button>
      </div>
    </form>
  )
}

export default DeleteAccount
