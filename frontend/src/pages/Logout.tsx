import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../context/AuthContext'

const Logout = () => {
  const navigate = useNavigate()
  const { setUser } = useAuth()
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    api.post('/logout')
      .then(() => {
        setUser(null)
        navigate('/login', { replace: true })
      })
      .catch(() => setFailed(true))
  }, [navigate, setUser])

  if (!failed) return null
  return (
    <div className="h-screen flex flex-col items-center justify-center space-y-4 bg-white dark:bg-black text-gray-900 dark:text-zinc-100">
      <p>You are still logged in because the server could not be reached.</p>
      <button onClick={() => window.location.reload()} className="underline">Try again</button>
    </div>
  )
}

export default Logout
