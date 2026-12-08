import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import Spinner from './Spinner'

const ProtectedRoute = () => {
  const { user, status } = useAuth()

  if (status === 'loading') {
    return <div className="h-screen flex items-center justify-center bg-white dark:bg-black"><Spinner /></div>
  }
  if (status === 'error' && !user) {
    return (
      <div className="h-screen flex flex-col items-center justify-center space-y-4 bg-white dark:bg-black text-gray-900 dark:text-zinc-100">
        <p>The server could not be reached.</p>
        <button onClick={() => window.location.reload()} className="underline">Try again</button>
      </div>
    )
  }
  return user ? <Outlet /> : <Navigate to="/login" replace />
}

export default ProtectedRoute
