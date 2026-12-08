import React, { useState, useRef } from 'react'
import { api, errorMessage } from '../lib/api'
import { toast } from 'react-toastify'
import { UploadCloud, Link as LinkIcon, FileText } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'

const Home: React.FC = () => {
    const [file, setFile] = useState<File | null>(null)
    const [link, setLink] = useState('')
    const [alias, setAlias] = useState('')
    const [password, setPassword] = useState('')
    const [isConfidential, setIsConfidential] = useState(false)
    const [loading, setLoading] = useState(false)
    const [uploadType, setUploadType] = useState<'file' | 'link'>('file')
    const fileInputRef = useRef<HTMLInputElement>(null)
    
    const navigate = useNavigate()
    

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files[0]) {
            setFile(e.target.files[0])
            if (!alias) {
                setAlias(e.target.files[0].name.split('.')[0])
            }
        }
    }

    const handleUpload = async (e: React.FormEvent) => {
        e.preventDefault()
        
        if (uploadType === 'file' && (!file || !alias.trim())) return
        if (uploadType === 'link' && (!link.trim() || !alias.trim())) return

        if (isConfidential && password.length < 8) {
            toast.error("Password must be at least 8 characters.")
            return
        }

        setLoading(true)
        const toastId = toast.loading("Uploading and processing your document...")

        try {
            let documentId = null;

            if (uploadType === 'file' && file) {
                const formData = new FormData()
                formData.append('file', file)
                formData.append('alias', alias)
                formData.append('is_confidential', isConfidential ? "yes" : "no")
                if (isConfidential && password) {
                    formData.append('password', password)
                }

                const response = await api.post(`/file`, formData, {
                    headers: {
                        'Content-Type': 'multipart/form-data',
                    },
                })
                documentId = response.data.id
            } else if (uploadType === 'link') {
                const payload = {
                    filelink: link,
                    alias,
                    is_confidential: isConfidential ? "yes" : "no",
                    ...(isConfidential && password ? { password } : {}),
                }

                const response = await api.post(`/link`, payload, {
                    headers: {
                        'Content-Type': 'application/json',
                    },
                })
                documentId = response.data.id
            }

            toast.update(toastId, { render: "Uploaded. Processing will continue in the background.", type: "success", isLoading: false, autoClose: 3000 })
            
            if (documentId) {
                setTimeout(() => {
                    navigate(`/chats/${documentId}`)
                }, 500)
            }
        } catch (error) {
            console.error('Upload failed:', error)
            toast.update(toastId, { render: errorMessage(error, "Upload failed."), type: "error", isLoading: false, autoClose: 3000 })
        } finally {
            setLoading(false)
        }
    }

    return (
        <div className="flex-1 flex flex-col items-center justify-center h-full px-4 overflow-y-auto bg-white dark:bg-black transition-colors">
            <div className="w-full max-w-[800px] flex flex-col items-center justify-center my-auto pb-20">
                <h1 className="text-3xl md:text-[40px] font-medium text-gray-900 dark:text-zinc-50 mb-14 text-center tracking-tight leading-tight">
                    What can I help you with?
                </h1>

                <div className="w-full border border-gray-200 dark:border-zinc-800 rounded-2xl overflow-hidden bg-white dark:bg-zinc-900 shadow-sm transition-colors">
                    <div className="flex border-b border-gray-200 dark:border-zinc-800">
                        <button
                            className={`flex-1 py-4 text-[15px] font-medium flex items-center justify-center transition-colors ${uploadType === 'file' ? 'text-gray-900 dark:text-zinc-50 bg-gray-50 dark:bg-zinc-800/50' : 'text-gray-500 dark:text-zinc-400 hover:bg-gray-50/50 dark:hover:bg-zinc-900'}`}
                            onClick={() => setUploadType('file')}
                        >
                            <FileText className="w-5 h-5 mr-2.5" /> File Upload
                        </button>
                        <button
                            className={`flex-1 py-4 text-[15px] font-medium flex items-center justify-center transition-colors border-l border-gray-200 dark:border-zinc-800 ${uploadType === 'link' ? 'text-gray-900 dark:text-zinc-50 bg-gray-50 dark:bg-zinc-800/50' : 'text-gray-500 dark:text-zinc-400 hover:bg-gray-50/50 dark:hover:bg-zinc-900'}`}
                            onClick={() => setUploadType('link')}
                        >
                            <LinkIcon className="w-5 h-5 mr-2.5" /> Web Link
                        </button>
                    </div>

                    <form onSubmit={handleUpload} className="p-8 md:p-10 space-y-8">
                        {uploadType === 'file' ? (
                            <div 
                                className={`border border-dashed rounded-xl p-12 flex flex-col items-center justify-center text-center cursor-pointer transition-colors ${file ? 'border-gray-800 dark:border-zinc-400 bg-gray-50 dark:bg-zinc-800/50' : 'border-gray-300 dark:border-zinc-700 hover:bg-gray-50 dark:hover:bg-zinc-800/30'}`}
                                onClick={() => fileInputRef.current?.click()}
                            >
                                <input
                                    type="file"
                                    ref={fileInputRef}
                                    accept=".pdf,.docx,.txt,.mp3,.mp4,.wav,.m4a"
                                    onChange={handleFileChange}
                                    className="hidden"
                                />
                                {file ? (
                                    <>
                                        <FileText className="w-8 h-8 mb-3 text-gray-800 dark:text-zinc-300" />
                                        <p className="text-gray-900 dark:text-zinc-50 font-medium text-[16px] truncate max-w-sm">{file.name}</p>
                                    </>
                                ) : (
                                    <>
                                        <UploadCloud className="w-10 h-10 mb-4 text-gray-400 dark:text-zinc-500" />
                                        <p className="text-gray-700 dark:text-zinc-300 text-[16px] font-medium mb-1.5">Click or drag file here</p>
                                        <p className="text-gray-500 dark:text-zinc-500 text-[14px]">Supports PDF, DOCX, TXT, Audio, Video</p>
                                    </>
                                )}
                            </div>
                        ) : (
                            <div>
                                <label className="block text-[15px] font-medium text-gray-900 dark:text-zinc-200 mb-2">URL Link</label>
                                <input
                                    type="url"
                                    placeholder="https://example.com/article"
                                    value={link}
                                    onChange={(e) => setLink(e.target.value)}
                                    className="w-full h-12 px-4 bg-white dark:bg-black border border-gray-300 dark:border-zinc-700 rounded-xl focus:outline-none focus:border-gray-900 dark:focus:border-zinc-300 transition-colors text-[16px] dark:placeholder-zinc-500"
                                    required
                                />
                            </div>
                        )}

                        <div>
                            <label className="block text-[15px] font-medium text-gray-900 dark:text-zinc-200 mb-2">Alias / Title</label>
                            <input
                                type="text"
                                placeholder="e.g. Research Paper"
                                value={alias}
                                onChange={(e) => setAlias(e.target.value)}
                                className="w-full h-12 px-4 bg-white dark:bg-black border border-gray-300 dark:border-zinc-700 rounded-xl focus:outline-none focus:border-gray-900 dark:focus:border-zinc-300 transition-colors text-[16px] dark:placeholder-zinc-500"
                                required
                            />
                        </div>

                        <div className="pt-2">
                            <label className="flex items-center space-x-3 cursor-pointer select-none">
                                <input 
                                    type="checkbox" 
                                    className="w-5 h-5 rounded border-gray-300 dark:border-zinc-600 text-black dark:text-white focus:ring-black dark:focus:ring-white bg-white dark:bg-zinc-900 transition-colors"
                                    checked={isConfidential} 
                                    onChange={(e) => setIsConfidential(e.target.checked)} 
                                />
                                <span className="text-[15px] font-medium text-gray-900 dark:text-zinc-200">Confidential document</span>
                            </label>
                            
                            {isConfidential && (
                                <div className="mt-4 pl-8">
                                    <input
                                        type="password"
                                        placeholder="Set a password (min 8 characters)"
                                        value={password}
                                        onChange={(e) => setPassword(e.target.value)}
                                        className="w-full h-12 px-4 bg-white dark:bg-black border border-gray-300 dark:border-zinc-700 rounded-xl focus:outline-none focus:border-gray-900 dark:focus:border-zinc-300 transition-colors text-[16px] dark:placeholder-zinc-500"
                                        required
                                    />
                                    <p className="mt-2 text-[13px] text-gray-500 dark:text-zinc-400">
                                        Encrypted in our storage, and we can't recover a forgotten password.
                                    </p>
                                </div>
                            )}
                            <p className="mt-4 text-[13px] text-gray-500 dark:text-zinc-400">
                                Content, including confidential documents, is sent to Cohere, and audio to AssemblyAI, for processing. <Link to="/privacy" className="underline">Privacy</Link>
                            </p>
                        </div>

                        <div className="pt-6 flex justify-end border-t border-gray-200 dark:border-zinc-800 mt-8">
                            <button
                                type="submit"
                                disabled={loading || (uploadType === 'file' && !file) || (uploadType === 'link' && !link) || !alias.trim()}
                                className="bg-black dark:bg-white text-white dark:text-black h-12 px-8 rounded-xl text-[15px] font-medium transition-colors hover:bg-gray-800 dark:hover:bg-gray-200 disabled:opacity-50 disabled:cursor-not-allowed shadow-sm"
                            >
                                {loading ? 'Uploading...' : 'Upload & Chat'}
                            </button>
                        </div>
                    </form>
                </div>
            </div>
        </div>
    )
}

export default Home
