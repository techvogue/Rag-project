import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { PieChart, Pie, Cell, Tooltip, Legend } from 'recharts'
import DeleteAccount from '../components/DeleteAccount'
import Spinner from '../components/Spinner'
import { useTheme } from '../context/ThemeContext'

// Adjusted pie chart colors for better contrast in both themes
const COLORS_LIGHT = ['#111111', '#666666', '#cccccc'] 
const COLORS_DARK = ['#ffffff', '#a1a1aa', '#3f3f46'] 

interface ProfileData {
  name: string
  email: string
  total_qna: number
  total_uploads: number
  total_documents: number
  total_audio: number
  total_video: number
}

const Profile = () => {
  const [profile, setProfile] = useState<ProfileData | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  
  const { isDark } = useTheme()

  useEffect(() => {
    const fetchProfile = async () => {
      try {
        const response = await api.get(`/profile`)
        setProfile(response.data)
      } catch (error) {
        console.error('Failed to load profile:', error)
      } finally {
        setLoading(false)
      }
    }
    fetchProfile()
  }, [])

  const data = profile ? [
    { name: 'Documents', value: profile.total_documents },
    { name: 'Audio', value: profile.total_audio },
    { name: 'Video', value: profile.total_video },
  ].filter(item => item.value > 0) : [] 

  const activeColors = isDark ? COLORS_DARK : COLORS_LIGHT

  return (
    <div className="flex-1 overflow-y-auto px-4 py-10 md:py-12 bg-white dark:bg-black transition-colors">
      <div className="max-w-[800px] mx-auto w-full">
        <h1 className="text-[28px] font-semibold tracking-tight text-gray-900 dark:text-zinc-50 mb-10">Profile</h1>
        
        {loading ? (
          <div className="flex justify-center py-24">
            <Spinner />
          </div>
        ) : profile ? (
          <div className="space-y-8">
            <div className="border border-gray-200 dark:border-zinc-800 rounded-2xl overflow-hidden bg-white dark:bg-zinc-900 shadow-sm transition-colors">
              <div className="px-6 py-4 border-b border-gray-200 dark:border-zinc-800 bg-gray-50 dark:bg-zinc-800/50">
                <h2 className="text-[13px] font-semibold uppercase tracking-widest text-gray-500 dark:text-zinc-400">Account Details</h2>
              </div>
              <div className="divide-y divide-gray-200 dark:divide-zinc-800">
                <div className="flex justify-between px-6 py-5">
                  <span className="text-gray-500 dark:text-zinc-400 text-[15px]">Name</span>
                  <span className="font-medium text-gray-900 dark:text-zinc-100 text-[15px]">{profile.name}</span>
                </div>
                <div className="flex justify-between px-6 py-5">
                  <span className="text-gray-500 dark:text-zinc-400 text-[15px]">Email</span>
                  <span className="font-medium text-gray-900 dark:text-zinc-100 text-[15px]">{profile.email}</span>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="border border-gray-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 rounded-2xl p-8 flex flex-col justify-center items-center space-y-4 shadow-sm transition-colors">
                <span className="text-6xl font-light tracking-tighter text-gray-900 dark:text-zinc-50">{profile.total_uploads}</span>
                <span className="text-[13px] font-semibold text-gray-500 dark:text-zinc-400 uppercase tracking-widest">Total Uploads</span>
              </div>
              <div className="border border-gray-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 rounded-2xl p-8 flex flex-col justify-center items-center space-y-4 shadow-sm transition-colors">
                <span className="text-6xl font-light tracking-tighter text-gray-900 dark:text-zinc-50">{profile.total_qna}</span>
                <span className="text-[13px] font-semibold text-gray-500 dark:text-zinc-400 uppercase tracking-widest">Questions Asked</span>
              </div>
            </div>

            {data.length > 0 && (
              <div className="border border-gray-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 rounded-2xl overflow-hidden flex flex-col items-center shadow-sm transition-colors">
                <div className="w-full px-6 py-4 border-b border-gray-200 dark:border-zinc-800 bg-gray-50 dark:bg-zinc-800/50">
                  <h2 className="text-[13px] font-semibold uppercase tracking-widest text-gray-500 dark:text-zinc-400">Upload Breakdown</h2>
                </div>
                <div className="py-12 w-full flex justify-center">
                  <PieChart width={320} height={240}>
                    <Pie
                      dataKey="value"
                      isAnimationActive={false} 
                      data={data}
                      cx="50%"
                      cy="50%"
                      outerRadius={90}
                      innerRadius={60} 
                      fill="#111111"
                      paddingAngle={3}
                      stroke="none"
                    >
                      {data.map((_, index) => (
                        <Cell key={`cell-${index}`} fill={activeColors[index % activeColors.length]} />
                      ))}
                    </Pie>
                    <Tooltip 
                      contentStyle={{ 
                        borderRadius: '12px', 
                        border: isDark ? '1px solid #27272A' : '1px solid #E5E5E5', 
                        backgroundColor: isDark ? '#18181B' : '#FFFFFF',
                        boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)'
                      }}
                      itemStyle={{ color: isDark ? '#F4F4F5' : '#111111' }}
                    />
                    <Legend 
                      iconType="circle" 
                      wrapperStyle={{ fontSize: '14px', color: isDark ? '#A1A1AA' : '#666666' }} 
                    />
                  </PieChart>
                </div>
              </div>
            )}

            <DeleteAccount />
          </div>
        ) : (
          <div className="bg-red-50 dark:bg-red-950/30 text-red-700 dark:text-red-400 p-4 rounded-xl border border-red-100 dark:border-red-900/50 text-[15px] font-medium">
            Failed to load profile data.
          </div>
        )}
      </div>
    </div>
  )
}

export default Profile
