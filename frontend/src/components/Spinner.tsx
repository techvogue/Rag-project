import React from 'react'

interface SpinnerProps {
  message?: string
}

const Spinner: React.FC<SpinnerProps> = ({ message }) => {
  return (
    <div className="flex flex-col items-center justify-center py-6">
      <div className="w-8 h-8 border-[3px] border-gray-200 dark:border-zinc-800 border-t-black dark:border-t-white rounded-full animate-spin transition-colors" />
      {message && <p className="mt-4 text-gray-500 dark:text-zinc-400 font-medium text-[15px]">{message}</p>}
    </div>
  )
}

export default Spinner
