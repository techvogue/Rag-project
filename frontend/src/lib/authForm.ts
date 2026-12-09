// Shared styles of the login-style forms
export const inputClass =
  'w-full h-12 px-4 bg-white dark:bg-black border border-gray-300 dark:border-zinc-700 rounded-xl text-[15px] focus:outline-none focus:ring-1 focus:ring-black focus:border-black dark:focus:ring-white dark:focus:border-white transition-colors dark:placeholder-zinc-500'
export const buttonClass =
  'w-full flex items-center justify-center space-x-2 bg-black dark:bg-white text-white dark:text-black h-12 rounded-xl text-[15px] font-medium hover:bg-gray-800 dark:hover:bg-gray-200 disabled:opacity-50 disabled:cursor-not-allowed transition-colors mt-2'
export const errorClass =
  'p-4 text-[14px] text-red-700 dark:text-red-400 bg-red-50 dark:bg-red-950/30 border border-red-100 dark:border-red-900/50 rounded-xl font-medium'
export const noticeClass =
  'p-4 text-[14px] text-green-800 dark:text-green-400 bg-green-50 dark:bg-green-950/30 border border-green-100 dark:border-green-900/50 rounded-xl font-medium'

// Email links carry the token after "#", so it never reaches server logs
export const readTokenFromUrl = (): string =>
  new URLSearchParams(window.location.hash.slice(1)).get('token') ?? ''

// Removes the token from the address bar and browser history once it has been read
export const clearTokenFromUrl = (): void => {
  if (window.location.hash) {
    window.history.replaceState(null, '', window.location.pathname + window.location.search)
  }
}
