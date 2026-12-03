import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

// react-markdown escapes raw HTML by default, so AI output cannot inject markup.
export default function Markdown({ children }) {
  return (
    <div className="prose-cm text-[13px]">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={{ a: (p) => <a {...p} target="_blank" rel="noreferrer" /> }}>
        {children || ''}
      </ReactMarkdown>
    </div>
  )
}
