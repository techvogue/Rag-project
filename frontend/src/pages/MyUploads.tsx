import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import Spinner from '../components/Spinner'
import { toast } from 'react-toastify'
import { FileText, Trash2, MessageSquare } from 'lucide-react'

interface Document {
  id: string
  alias: string
  filetype: string
  created_at: string
}

const MyUploads = () => {
  const navigate = useNavigate()
  const [documents, setDocuments] = useState<Document[]>([])
  const [loading, setLoading] = useState(true)
  const [page, setPage] = useState(1)
  const limit = 5


  // Bumped after a delete to load the page again
  const [reload, setReload] = useState(0)

  useEffect(() => {
    let cancelled = false  // ignore a slow response for a page that is no longer shown
    const skip = (page - 1) * limit
    api.get(`/documents?skip=${skip}&limit=${limit}`)
      .then((response) => { if (!cancelled) setDocuments(response.data) })
      .catch((error) => console.error('Failed to fetch documents:', error))
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [page, reload])

  const goToPage = (next: number) => {
    setLoading(true)
    setPage(next)
  }

  const handleDelete = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation()
    if (!window.confirm("Are you sure you want to delete this document?")) return;
    try {
      const response = await api.delete(`/documents/${id}`)
      toast.success(response.data.message || 'Document deleted successfully.')
      setReload((n) => n + 1)
    } catch (error) {
      toast.error("Failed to delete document.")
      console.error("Failed to delete document:", error)
    }
  }

  return (
    <div className="flex-1 overflow-y-auto px-4 py-10 md:py-12 bg-white dark:bg-black transition-colors">
      <div className="max-w-[800px] mx-auto w-full flex flex-col">
        <h1 className="text-[28px] font-semibold tracking-tight text-gray-900 dark:text-zinc-50 mb-10">My Uploads</h1>

        {loading ? (
          <div className="flex justify-center py-24">
            <Spinner />
          </div>
        ) : documents.length > 0 ? (
          <div className="flex flex-col space-y-0 border-t border-gray-200 dark:border-zinc-800 transition-colors">
            {documents.map((doc) => (
              <div
                key={doc.id}
                onClick={() => navigate(`/chats/${doc.id}`)}
                className="flex items-center justify-between py-5 border-b border-gray-200 dark:border-zinc-800 group cursor-pointer hover:bg-gray-50/50 dark:hover:bg-zinc-900/30 transition-colors -mx-4 px-4 rounded-xl"
              >
                <div className="flex items-center space-x-5">
                  <div className="w-10 h-10 rounded-xl bg-gray-50 dark:bg-zinc-900 border border-gray-200 dark:border-zinc-800 flex items-center justify-center text-gray-500 dark:text-zinc-400 shrink-0 transition-colors">
                    <FileText className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="font-medium text-[16px] text-gray-900 dark:text-zinc-100 line-clamp-1">{doc.alias}</h3>
                    <div className="flex items-center text-[14px] text-gray-500 dark:text-zinc-400 mt-1 space-x-2.5">
                      <span className="uppercase tracking-wider font-semibold">{doc.filetype}</span>
                      <span>&bull;</span>
                      <span>{new Date(doc.created_at).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' })}</span>
                    </div>
                  </div>
                </div>

                <div className="flex items-center space-x-2 md:opacity-0 md:group-hover:opacity-100 transition-opacity">
                  <button
                    onClick={(e) => { e.stopPropagation(); navigate(`/chats/${doc.id}`) }}
                    className="p-2.5 text-gray-500 dark:text-zinc-400 hover:text-gray-900 dark:hover:text-zinc-100 hover:bg-gray-100 dark:hover:bg-zinc-800 rounded-lg transition-colors"
                    title="Open Chat"
                  >
                    <MessageSquare className="w-5 h-5" />
                  </button>
                  <button
                    onClick={(e) => handleDelete(doc.id, e)}
                    className="p-2.5 text-gray-500 dark:text-zinc-400 hover:text-red-600 dark:hover:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/30 rounded-lg transition-colors"
                    title="Delete Document"
                  >
                    <Trash2 className="w-5 h-5" />
                  </button>
                </div>
              </div>
            ))}

            {/* Pagination */}
            <div className="flex items-center justify-between py-6 mt-4">
              <span className="text-[14px] font-medium text-gray-500 dark:text-zinc-400">Page {page}</span>
              <div className="flex space-x-3">
                <button
                  onClick={() => goToPage(page - 1)}
                  disabled={page === 1}
                  className="px-4 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 text-gray-700 dark:text-zinc-300 text-[14px] font-medium hover:bg-gray-50 dark:hover:bg-zinc-900 disabled:opacity-40 disabled:hover:bg-transparent transition-colors"
                >
                  Previous
                </button>
                <button
                  onClick={() => goToPage(page + 1)}
                  disabled={documents.length < limit}
                  className="px-4 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 text-gray-700 dark:text-zinc-300 text-[14px] font-medium hover:bg-gray-50 dark:hover:bg-zinc-900 disabled:opacity-40 disabled:hover:bg-transparent transition-colors"
                >
                  Next
                </button>
              </div>
            </div>
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center text-center py-24 space-y-4">
            <div className="text-gray-400 dark:text-zinc-600">
              <FileText className="w-10 h-10" />
            </div>
            <div className="space-y-1">
              <p className="text-gray-900 dark:text-zinc-100 font-medium text-[16px]">No documents yet</p>
              <p className="text-gray-500 dark:text-zinc-400 text-[15px]">Upload a file or link to get started.</p>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export default MyUploads
