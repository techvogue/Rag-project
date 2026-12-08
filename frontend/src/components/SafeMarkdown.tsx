import ReactMarkdown, { Components } from 'react-markdown'
import rehypeHighlight from 'rehype-highlight'

// Answers can be influenced by text in an uploaded document. Images load on their own
// and links can hide their target, so either could leak data. Both become plain text.
const components: Components = {
  img: ({ alt }) => <span>{alt}</span>,
  a: ({ href, children }) => <span>{children}{href ? ` (${href})` : ''}</span>,
}

const SafeMarkdown = ({ children }: { children: string }) => (
  <ReactMarkdown rehypePlugins={[rehypeHighlight]} components={components}>{children}</ReactMarkdown>
)

export default SafeMarkdown
