import { ReactNode } from 'react'
import { Sun, Moon } from 'lucide-react'
import { useTheme } from '../context/ThemeContext'

interface AuthLayoutProps {
  children: ReactNode
}

export const AuthLayout = ({ children }: AuthLayoutProps) => {
  const { theme, setTheme } = useTheme()

  const toggleTheme = () => {
    setTheme(theme === 'light' ? 'dark' : 'light')
  }

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-black flex flex-col font-sans text-gray-900 dark:text-zinc-100 transition-colors">
      <div className="w-full p-6 flex items-center justify-between max-w-7xl mx-auto">
        <div className="font-logo font-bold text-[24px] tracking-widest flex items-baseline">
            <span className="text-blue-600 dark:text-blue-500">Insightflow</span>
            <span className="text-red-500 text-[40px] leading-[0] relative top-[4px]">.</span>
        </div>
        <button 
          onClick={toggleTheme}
          className="p-2.5 rounded-full text-gray-600 hover:bg-gray-200 dark:text-zinc-400 dark:hover:bg-zinc-800 transition-colors"
          title="Toggle Theme"
        >
          {theme === 'light' ? <Moon className="w-5 h-5" /> : <Sun className="w-5 h-5" />}
        </button>
      </div>

      <div className="flex-1 flex flex-col items-center justify-center px-4 pb-20">
        <div className="w-full max-w-[420px] bg-white dark:bg-[#0a0a0a] border border-gray-200 dark:border-zinc-800 rounded-2xl shadow-sm p-8 sm:p-10 space-y-8 transition-colors">
          {children}
        </div>
      </div>
    </div>
  )
}
