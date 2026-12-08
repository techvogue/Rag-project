import { Component, ReactNode } from 'react'

export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <div className="h-screen flex flex-col items-center justify-center space-y-4 bg-white dark:bg-black text-gray-900 dark:text-zinc-100">
        <p>Something went wrong.</p>
        <button onClick={() => window.location.assign('/')} className="underline">Reload the app</button>
      </div>
    )
  }
}
