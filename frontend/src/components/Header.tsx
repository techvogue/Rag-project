import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Menu, X } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

const Header = () => {
  const [isMenuOpen, setIsMenuOpen] = useState(false)
  const navigate = useNavigate()
  
  // Check if user is logged in
  const { user: token } = useAuth()

  const toggleMenu = () => setIsMenuOpen(!isMenuOpen)

  const handleLogout = () => {
    navigate('/logout')
  }

  return (
    <>
      <header className="fixed top-0 left-0 w-full flex justify-between items-center px-6 h-14 bg-white border-b border-gray-200 z-50">
        <Link to="/" className="font-semibold text-base tracking-tight text-black flex items-center gap-2">
          <div className="w-5 h-5 bg-black rounded-sm"></div>
          Insightflow
        </Link>
        
        {token && (
          <div className="hidden md:flex items-center space-x-6 text-sm font-medium text-gray-500">
            <Link to="/" className="hover:text-black transition-colors">Home</Link>
            <Link to="/myUploads" className="hover:text-black transition-colors">Documents</Link>
            <Link to="/profile" className="hover:text-black transition-colors">Profile</Link>
            <button onClick={handleLogout} className="hover:text-black transition-colors">Logout</button>
          </div>
        )}

        {token && (
          <button onClick={toggleMenu} className="md:hidden text-gray-800">
            {isMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        )}
      </header>

      {/* Mobile Menu */}
      {isMenuOpen && token && (
        <div className="fixed inset-0 top-14 bg-white z-40 md:hidden flex flex-col p-6 space-y-6 text-lg font-medium text-gray-600 border-b border-gray-100">
          <Link to="/" onClick={toggleMenu} className="hover:text-black">Home</Link>
          <Link to="/myUploads" onClick={toggleMenu} className="hover:text-black">Documents</Link>
          <Link to="/profile" onClick={toggleMenu} className="hover:text-black">Profile</Link>
          <button onClick={() => { toggleMenu(); handleLogout(); }} className="text-left hover:text-black">Logout</button>
        </div>
      )}
      
      {/* Spacer to prevent content from hiding under the fixed header */}
      <div className="h-14 w-full shrink-0"></div>
    </>
  )
}

export default Header
