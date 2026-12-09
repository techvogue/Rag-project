import { Link } from 'react-router-dom'

const sections: [string, string[]][] = [
  ['What we store', [
    'Your name, email address and a one-way hash of your password.',
    'The text extracted from your uploads, its summary, a search index, and your questions and answers.',
    'Uploaded files themselves are encrypted while they wait to be processed and deleted afterwards.',
  ]],
  ['Who processes your content', [
    'Cohere receives document text to build the search index and write summaries, and receives your questions, recent chat and matching excerpts to answer them.',
    'AssemblyAI receives the audio of audio and video uploads to transcribe it.',
    'YouTube or the linked website is contacted when you submit a link.',
    'Resend receives your name and email address to send account emails (email confirmation and password reset). We send no marketing emails.',
    'This also applies to confidential documents.',
  ]],
  ['Confidential documents', [
    'Their text, summary, search index and chats are encrypted with a key made from the document password. We cannot recover a forgotten document password.',
    'The document title, link and file type are not encrypted.',
    'The server handles the text and password in memory while processing the document and while it is unlocked. Until processing ends, the password is also stored encrypted.',
  ]],
  ['Cookies', [
    'We use one cookie to keep you logged in and one to recognize browsers you have logged in from. Neither is used for advertising or tracking.',
  ]],
  ['Deleting your data', [
    'Deleting a document removes its text, index and chats. Deleting your account, from the Profile page, removes your account and all documents.',
    'Copies held by the processors above follow their own retention rules. Backups may keep data for a limited time.',
  ]],
]

const Privacy = () => (
  <div className="min-h-screen bg-white dark:bg-black text-gray-900 dark:text-zinc-100 px-4 py-12 transition-colors">
    <main className="max-w-[720px] mx-auto space-y-8">
      <Link to="/" className="underline text-[15px]">Back to InsightFlow</Link>
      <h1 className="text-[28px] font-semibold tracking-tight">Privacy</h1>
      {sections.map(([title, items]) => (
        <section key={title} className="space-y-3">
          <h2 className="text-[18px] font-semibold">{title}</h2>
          <ul className="list-disc pl-5 space-y-2 text-[15px] text-gray-700 dark:text-zinc-300">
            {items.map((item) => <li key={item}>{item}</li>)}
          </ul>
        </section>
      ))}
    </main>
  </div>
)

export default Privacy
