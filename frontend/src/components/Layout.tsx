import { useState, useEffect } from 'react'
import { Outlet, Link, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { MessageSquare, Plus, Folder, User, LogOut, Menu, X, Sun, Moon, PanelLeftClose, PanelLeft } from 'lucide-react'
import { useTheme } from '../context/ThemeContext'
import { VerifyEmailBanner } from './VerifyEmailBanner'

interface Document {
  id: string
  alias: string
}

const Layout = () => {
  const [documents, setDocuments] = useState<Document[]>([])
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false)
  const [isDesktopSidebarOpen, setIsDesktopSidebarOpen] = useState(true)
  const location = useLocation()
  const navigate = useNavigate()
  const { theme, setTheme } = useTheme()

  useEffect(() => {
    const fetchDocuments = async () => {
      try {
        const response = await api.get(`/documents?skip=0&limit=30`)
        setDocuments(response.data)
      } catch (error) {
        console.error('Failed to fetch sidebar documents:', error)
      }
    }
    fetchDocuments()
  }, [location.pathname])

  const handleLogout = () => {
    navigate('/logout')
  }

  const toggleTheme = () => {
    setTheme(theme === 'light' ? 'dark' : 'light')
  }

  // A plain function, not a component: a component defined in here would remount on every render
  const renderSidebar = (isMobile = false) => (
    <div className="flex flex-col h-full w-[280px] md:w-[260px] shrink-0 text-[15px]">
      
      {/* HEADER LOGO & CLOSE */}
      <div className="flex items-center justify-between p-4 md:px-5 md:pt-8 md:pb-3">
        <Link to="/" onClick={() => setIsMobileMenuOpen(false)} className="font-logo font-bold text-[24px] tracking-widest flex items-baseline">
          <span className="text-blue-600 dark:text-blue-500">Insightflow</span>
          <span className="text-red-500 text-[40px] leading-[0] relative top-[4px]">.</span>
        </Link>
        {isMobile ? (
          <button onClick={() => setIsMobileMenuOpen(false)} className="p-1.5 -mr-1.5 text-gray-500 hover:text-black dark:text-zinc-400 dark:hover:text-white transition-colors">
            <X className="w-5 h-5" />
          </button>
        ) : (
          <button onClick={() => setIsDesktopSidebarOpen(false)} className="hidden md:block p-1.5 -mr-1.5 text-gray-500 hover:text-black dark:text-zinc-400 dark:hover:text-white transition-colors" title="Close sidebar">
            <PanelLeftClose className="w-[18px] h-[18px]" />
          </button>
        )}
      </div>

      <div className="p-3 md:px-3">
        <Link 
          to="/" 
          onClick={() => setIsMobileMenuOpen(false)}
          className="flex items-center space-x-3 px-3 py-2.5 text-black dark:text-white hover:bg-gray-200 dark:hover:bg-zinc-900 rounded-lg transition-colors font-medium"
        >
          <div className="w-[22px] h-[22px] bg-black dark:bg-white rounded-md flex items-center justify-center shrink-0">
            <Plus className="w-3.5 h-3.5 text-white dark:text-black" />
          </div>
          <span>New chat</span>
        </Link>
      </div>

      <div className="flex-1 overflow-y-auto px-3 py-2 scrollbar-thin">
        <div className="text-[13px] font-semibold text-gray-500 dark:text-zinc-500 mb-3 px-3 uppercase tracking-widest">Recent</div>
        <div className="space-y-1">
          {documents.map((doc) => {
            const isActive = location.pathname === `/chats/${doc.id}`
            return (
              <Link
                key={doc.id}
                to={`/chats/${doc.id}`}
                onClick={() => setIsMobileMenuOpen(false)}
                className={`flex items-center space-x-3 px-3 py-2.5 rounded-lg transition-colors truncate ${isActive ? 'bg-gray-200 dark:bg-zinc-800 text-black dark:text-white font-medium' : 'text-gray-700 dark:text-zinc-300 hover:bg-gray-100 dark:hover:bg-zinc-900/80'}`}
              >
                <MessageSquare className="w-[18px] h-[18px] shrink-0 opacity-70" />
                <span className="truncate">{doc.alias}</span>
              </Link>
            )
          })}
        </div>
      </div>

      <div className="p-3 border-t border-gray-200 dark:border-zinc-800 space-y-1">
        <button 
          onClick={toggleTheme}
          title={theme === 'light' ? 'Switch to Dark Theme' : 'Switch to Light Theme'}
          className="w-full flex items-center space-x-3 px-3 py-2.5 rounded-lg transition-colors text-gray-700 dark:text-zinc-300 hover:bg-gray-100 dark:hover:bg-zinc-900/80"
        >
          {theme === 'light' ? <Moon className="w-[18px] h-[18px] opacity-70" /> : <Sun className="w-[18px] h-[18px] opacity-70" />}
          <span>{theme === 'light' ? 'Dark Theme' : 'Light Theme'}</span>
        </button>
        <Link 
          to="/myUploads" 
          onClick={() => setIsMobileMenuOpen(false)}
          className={`flex items-center space-x-3 px-3 py-2.5 rounded-lg transition-colors ${location.pathname === '/myUploads' ? 'bg-gray-200 dark:bg-zinc-800 text-black dark:text-white font-medium' : 'text-gray-700 dark:text-zinc-300 hover:bg-gray-100 dark:hover:bg-zinc-900/80'}`}
        >
          <Folder className="w-[18px] h-[18px] shrink-0 opacity-70" />
          <span>My Uploads</span>
        </Link>
        <Link 
          to="/profile" 
          onClick={() => setIsMobileMenuOpen(false)}
          className={`flex items-center space-x-3 px-3 py-2.5 rounded-lg transition-colors ${location.pathname === '/profile' ? 'bg-gray-200 dark:bg-zinc-800 text-black dark:text-white font-medium' : 'text-gray-700 dark:text-zinc-300 hover:bg-gray-100 dark:hover:bg-zinc-900/80'}`}
        >
          <User className="w-[18px] h-[18px] shrink-0 opacity-70" />
          <span>Profile</span>
        </Link>
        <button 
          onClick={handleLogout}
          className="w-full flex items-center space-x-3 px-3 py-2.5 rounded-lg transition-colors text-gray-700 dark:text-zinc-300 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/30 dark:hover:text-red-400"
        >
          <LogOut className="w-[18px] h-[18px] shrink-0 opacity-70" />
          <span>Logout</span>
        </button>
      </div>
    </div>
  )

  return (
    <div className="flex h-screen w-full bg-white dark:bg-black font-sans text-gray-900 dark:text-zinc-100 overflow-hidden transition-colors">
      
      {/* DESKTOP SIDEBAR */}
      <div className={`hidden md:flex flex-col h-full bg-[#F9F9F9] dark:bg-[#0a0a0a] border-r border-gray-200 dark:border-zinc-800 transition-all duration-300 ease-in-out ${isDesktopSidebarOpen ? 'w-[260px]' : 'w-0 border-r-0 opacity-0 overflow-hidden'}`}>
        {renderSidebar()}
      </div>

      {/* MOBILE HEADER */}
      <div className="md:hidden fixed top-0 left-0 right-0 h-14 border-b border-gray-200 dark:border-zinc-800 bg-white dark:bg-black z-20 flex items-center px-4 justify-between transition-colors">
        <button onClick={() => setIsMobileMenuOpen(true)} className="p-2 -ml-2 text-gray-700 dark:text-zinc-300">
          <Menu className="w-5 h-5" />
        </button>
        <div className="font-logo font-bold text-[24px] tracking-widest flex items-baseline">
            <span className="text-blue-600 dark:text-blue-500">Insightflow</span>
            <span className="text-red-500 text-[40px] leading-[0] relative top-[4px]">.</span>
        </div>
        <div className="w-9" /> 
      </div>

      {/* MOBILE DRAWER */}
      {isMobileMenuOpen && (
        <div className="md:hidden fixed inset-0 z-30 flex">
          <div className="absolute inset-0 bg-black/40 dark:bg-black/60 transition-opacity" onClick={() => setIsMobileMenuOpen(false)} />
          <div className="relative h-full flex flex-col shadow-2xl bg-[#F9F9F9] dark:bg-[#0a0a0a]">
             {renderSidebar(true)}
          </div>
        </div>
      )}

      {/* MAIN CONTENT AREA */}
      <div className="flex-1 flex flex-col h-full w-full overflow-hidden relative pt-14 md:pt-0">
        
        {/* DESKTOP TOGGLE BUTTON (Floating when closed) */}
        {!isDesktopSidebarOpen && (
          <div className="hidden md:flex absolute top-4 left-4 z-20">
            <button 
              onClick={() => setIsDesktopSidebarOpen(true)}
              className="p-2 text-gray-500 hover:text-black dark:text-zinc-400 dark:hover:text-white transition-colors bg-white dark:bg-[#0a0a0a] rounded-lg border border-gray-200 dark:border-zinc-800 shadow-sm"
              title="Open sidebar"
            >
              <PanelLeft className="w-5 h-5" />
            </button>
          </div>
        )}

        <VerifyEmailBanner />
        <Outlet />
      </div>
    </div>
  )
}

export default Layout
