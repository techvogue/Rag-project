import { createContext, Dispatch, ReactNode, SetStateAction, useContext, useEffect, useState } from 'react'
import { api, setSessionExpiredHandler } from '../lib/api'

export interface AuthUser {
  id: string
  name: string
  email: string
  email_verified?: boolean
}

type Status = 'loading' | 'ready' | 'error'

interface AuthContextType {
  user: AuthUser | null
  status: Status
  setUser: Dispatch<SetStateAction<AuthUser | null>>
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export const AuthProvider = ({ children }: { children: ReactNode }) => {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [status, setStatus] = useState<Status>('loading')

  useEffect(() => {
    // Older versions kept the token where scripts could read it
    for (const name of ['token', 'user']) document.cookie = `${name}=; Max-Age=0; path=/`

    setSessionExpiredHandler(() => setUser(null))
    api.get('/me')
      .then((res) => {
        setUser(res.data)
        setStatus('ready')
      })
      .catch((error) => setStatus(error.response?.status === 401 ? 'ready' : 'error'))
  }, [])

  return <AuthContext.Provider value={{ user, status, setUser }}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export const useAuth = () => {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used within AuthProvider')
  return context
}
