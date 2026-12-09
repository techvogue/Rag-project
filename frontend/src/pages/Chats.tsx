import { useState, useEffect, useRef } from "react";
import { api, API_BASE, CSRF_HEADERS, notifySessionExpired } from '../lib/api'
import Spinner from "../components/Spinner";
import { useParams } from "react-router-dom";
import { toast } from "react-toastify";
import SafeMarkdown from "../components/SafeMarkdown";
import "highlight.js/styles/github-dark.css";
import { Send, Lock, FileText } from "lucide-react";
import { useTheme } from '../context/ThemeContext'

interface QAItem {
  question: string;
  answer: string;
}

interface DocumentDetails {
  alias: string;
  summary: string;
  filetype: string;
  created_at: string;
  transcription?: string;
  is_confidential: string;
  status: "queued" | "processing" | "ready" | "failed";
  error?: string | null;
}

// A new key per document gives each document fresh state, so one document's chats
// or unlock state never carry over to another
const Chats: React.FC = () => {
  const { documentId } = useParams<{ documentId: string }>();
  return <DocumentChat key={documentId} documentId={documentId} />;
};

const DocumentChat: React.FC<{ documentId?: string }> = ({ documentId }) => {
  const [loading, setLoading] = useState(Boolean(documentId));
  const [documentDetails, setDocumentDetails] = useState<DocumentDetails | null>(null);
  const [qas, setQas] = useState<QAItem[]>([]);
  const [question, setQuestion] = useState("");
  const [sending, setSending] = useState(false);
  const [unlock, setUnlock] = useState(false);
  const [unlockToken, setUnlockToken] = useState<string | null>(null);
  const [unlockPassword, setUnlockPassword] = useState("");
  const { isDark } = useTheme();

  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [qas]);

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const load = async (firstLoad: boolean) => {
      try {
        const res = await api.get(`/documents/${documentId}`);
        if (cancelled) return;
        const details: DocumentDetails = res.data;
        setDocumentDetails(details);
        if (details.status === "queued" || details.status === "processing") {
          timer = setTimeout(() => load(false), 4000);
        } else if (details.status === "ready" && details.is_confidential !== "yes") {
          // Confidential chats are loaded after unlocking
          const chats = await api.get(`/qnaAll?document_id=${documentId}`);
          if (!cancelled) setQas(chats.data);
        }
      } catch (error) {
        console.error("Error loading document:", error);
        // Keep checking after a failed poll
        if (!cancelled && !firstLoad) timer = setTimeout(() => load(false), 10000);
      } finally {
        if (!cancelled && firstLoad) setLoading(false);
      }
    };

    if (documentId) load(true);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [documentId]);

  const setLastAnswer = (next: string | ((current: string) => string)) => {
    setQas((prev) =>
      prev.map((qa, i) =>
        i === prev.length - 1
          ? { ...qa, answer: typeof next === "function" ? next(qa.answer) : next }
          : qa
      )
    );
  };

  const handleAsk = async () => {
    if (!question.trim() || sending) return;

    const currentQuestion = question;
    setQuestion("");
    setQas((prev) => [...prev, { question: currentQuestion, answer: "" }]);
    setSending(true);

    try {
      const res = await fetch(`${API_BASE}/ask`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ...CSRF_HEADERS,
          ...(unlockToken ? { "X-Unlock-Token": unlockToken } : {}),
        },
        body: JSON.stringify({
          document_id: documentId,
          question: currentQuestion,
        }),
      });

      if (res.status === 403 && documentDetails?.is_confidential === "yes") {
        // The unlock expired: hide the content and ask for the password again
        setUnlock(false);
        setUnlockToken(null);
        setQas([]);
        setQuestion(currentQuestion);
        toast.error("Session expired. Unlock the document again.");
        return;
      }
      if (res.status === 401) {
        notifySessionExpired();
        return;
      }
      if (res.status === 429) {
        setLastAnswer("Too many requests. Please try again later.");
        return;
      }
      if (!res.ok) throw new Error("Network response was not ok");

      if (!res.body) throw new Error("Response has no body");

      // The backend streams the answer as plain text
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let aiResponse = "";

      while (true) {
        const { value, done } = await reader.read();
        aiResponse += done ? decoder.decode() : decoder.decode(value, { stream: true });
        setLastAnswer(aiResponse);
        if (done) break;
      }

      if (!aiResponse) setLastAnswer("No answer was returned. Please try again.");
    } catch (error) {
      console.error("Error asking question:", error);
      setLastAnswer(
        (partial) => `${partial ? `${partial}\n\n` : ""}Failed to generate an answer. Please try again.`
      );
      toast.error("Failed to generate answer");
    } finally {
      setSending(false);
    }
  };

  const handleUnlock = async () => {
    try {
      const res = await api.post(`/documents/${documentId}/unlock`, {
        password: unlockPassword,
      });
      setDocumentDetails((prev) => prev ? { ...prev, summary: res.data.summary, transcription: res.data.transcription } : prev);
      const chats = await api.get(`/qnaAll?document_id=${documentId}`, {
        headers: { "X-Unlock-Token": res.data.unlock_token },
      });
      setQas(chats.data);
      setUnlockToken(res.data.unlock_token);
      setUnlockPassword("");
      setUnlock(true);
      toast.success("Unlocked successfully");
    } catch (error) {
      console.error("Error unlocking document:", error);
      const status = (error as { response?: { status?: number } }).response?.status;
      toast.error(
        status === 429 ? "Too many attempts. Try again later." : status === 403 ? "Invalid password" : "Could not unlock the document"
      );
    }
  };

  if (loading) {
    return <div className="h-full flex items-center justify-center bg-white dark:bg-black transition-colors"><Spinner /></div>;
  }

  const isReady = documentDetails?.status === "ready";
  const isLocked = isReady && documentDetails?.is_confidential === "yes" && !unlock;

  return (
    <div className="flex flex-col h-full bg-white dark:bg-black relative font-sans transition-colors">
      
      <div className="absolute top-0 w-full flex justify-center z-10 pt-4 pointer-events-none">
        {documentDetails && (
          <div className="bg-white/80 dark:bg-zinc-900/80 backdrop-blur-md border border-gray-200 dark:border-zinc-800 px-4 py-2 rounded-full flex items-center space-x-2 text-[13px] font-medium text-gray-600 dark:text-zinc-400 shadow-sm pointer-events-auto transition-colors">
            <FileText className="w-3.5 h-3.5" />
            <span className="truncate max-w-[200px]">{documentDetails.alias}</span>
          </div>
        )}
      </div>

      <div className="flex-1 overflow-y-auto w-full flex flex-col items-center pt-20">
        <div className="w-full max-w-[960px] px-4 md:px-8 flex flex-col space-y-10 pb-48">
          
          {documentDetails && !isReady && (
            <div className="flex flex-col items-center justify-center h-[50vh] text-center space-y-3">
              {documentDetails.status === "failed" ? (
                <>
                  <h2 className="text-xl font-medium text-gray-900 dark:text-zinc-50">Processing failed</h2>
                  <p className="text-gray-500 dark:text-zinc-400 text-[16px]">{documentDetails.error}</p>
                </>
              ) : (
                <>
                  <Spinner />
                  <p className="text-gray-500 dark:text-zinc-400 text-[16px]">Processing your document. This can take a few minutes.</p>
                </>
              )}
            </div>
          )}

          {isLocked && (
             <div className="border border-gray-200 dark:border-zinc-800 bg-gray-50 dark:bg-zinc-900/50 p-8 rounded-2xl flex flex-col items-center justify-center space-y-5 max-w-sm mx-auto w-full mt-12 transition-colors">
                <Lock className="w-7 h-7 text-gray-900 dark:text-zinc-100" />
                <div className="text-center space-y-1">
                    <h3 className="text-[16px] font-semibold text-gray-900 dark:text-zinc-50">Confidential Document</h3>
                    <p className="text-[14px] text-gray-500 dark:text-zinc-400">Enter password to unlock</p>
                </div>
                <div className="flex w-full mt-2">
                    <input
                        type="password"
                        placeholder="Password"
                        className="flex-1 h-11 px-4 border border-gray-300 dark:border-zinc-700 bg-white dark:bg-black rounded-l-xl text-[15px] focus:outline-none focus:border-gray-900 dark:focus:border-zinc-300 dark:placeholder-zinc-500 transition-colors"
                        value={unlockPassword}
                        onChange={(e) => setUnlockPassword(e.target.value)}
                        onKeyDown={(e) => { if (e.key === 'Enter') handleUnlock(); }}
                    />
                    <button
                        onClick={handleUnlock}
                        className="bg-black dark:bg-white text-white dark:text-black px-5 rounded-r-xl text-[15px] font-medium hover:bg-gray-800 dark:hover:bg-gray-200 transition-colors"
                    >
                        Unlock
                    </button>
                </div>
             </div>
          )}

          {isReady && !isLocked && (
            <div className="flex flex-col space-y-10 w-full">
              {qas.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-[50vh] text-center space-y-3">
                  <h2 className="text-3xl font-medium text-gray-900 dark:text-zinc-50 tracking-tight">What can I help you with?</h2>
                  <p className="text-gray-500 dark:text-zinc-400 text-[16px]">Ask a question about {documentDetails?.alias}</p>
                </div>
              ) : (
                qas.map((qa, index) => (
                  <div key={index} className="flex flex-col space-y-8 w-full">
                    {/* User Message */}
                    <div className="flex justify-end w-full">
                      <div className="bg-gray-100 dark:bg-zinc-800 text-gray-900 dark:text-zinc-100 px-5 py-3.5 rounded-2xl max-w-[85%] text-[16px] leading-relaxed transition-colors">
                        {qa.question}
                      </div>
                    </div>

                    {/* AI Message */}
                    <div className="flex justify-start w-full">
                      <div className="text-gray-900 dark:text-zinc-100 text-[16px] leading-relaxed w-full transition-colors">
                        {qa.answer ? (
                          <div className={`prose prose-p:my-3 prose-pre:my-5 prose-pre:bg-gray-50 dark:prose-pre:bg-zinc-900 prose-pre:border prose-pre:border-gray-200 dark:prose-pre:border-zinc-800 prose-pre:p-5 prose-pre:rounded-xl prose-pre:text-[14px] prose-code:text-gray-900 dark:prose-code:text-zinc-100 prose-code:bg-gray-100 dark:prose-code:bg-zinc-800 prose-code:px-1.5 prose-code:py-0.5 prose-code:rounded max-w-none break-words ${isDark ? 'prose-invert' : ''}`}>
                            <SafeMarkdown>
                              {qa.answer}
                            </SafeMarkdown>
                          </div>
                        ) : (
                          <div className="flex items-center space-x-1.5 h-7 opacity-60">
                             <div className="w-2 h-2 bg-gray-900 dark:bg-white rounded-full animate-pulse"></div>
                             <div className="w-2 h-2 bg-gray-900 dark:bg-white rounded-full animate-pulse delay-150"></div>
                             <div className="w-2 h-2 bg-gray-900 dark:bg-white rounded-full animate-pulse delay-300"></div>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                ))
              )}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>
      </div>

      <div className="absolute bottom-0 left-0 w-full bg-gradient-to-t from-white via-white dark:from-black dark:via-black to-transparent pt-10 pb-6 md:pb-8 flex justify-center px-4 transition-colors">
        <div className="w-full max-w-[960px] relative flex items-end bg-white dark:bg-zinc-900 border border-gray-300 dark:border-zinc-700 rounded-2xl shadow-sm focus-within:border-gray-900 dark:focus-within:border-zinc-400 transition-colors">
          <textarea
            rows={1}
            placeholder="Message Insightflow..."
            className="flex-1 max-h-52 min-h-[56px] resize-none bg-transparent py-4 pl-5 pr-14 text-[16px] focus:outline-none text-gray-900 dark:text-zinc-100 placeholder-gray-500 dark:placeholder-zinc-500 leading-relaxed"
            value={question}
            onChange={(e) => {
              setQuestion(e.target.value);
              e.target.style.height = "auto";
              e.target.style.height = `${Math.min(e.target.scrollHeight, 208)}px`;
            }}
            onKeyDown={(e) => { 
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleAsk(); 
              }
            }}
            disabled={sending || !isReady || isLocked}
          />
          <div className="absolute right-2.5 bottom-2.5 flex items-center">
            <button
              className={`p-2 rounded-xl transition-colors flex items-center justify-center ${
                  sending || !question.trim() ? "bg-gray-100 dark:bg-zinc-800 text-gray-400 dark:text-zinc-600" : "bg-black dark:bg-white text-white dark:text-black hover:bg-gray-800 dark:hover:bg-gray-200"
              }`}
              onClick={handleAsk}
              disabled={sending || !question.trim() || !isReady || isLocked}
            >
              <Send className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Chats;
