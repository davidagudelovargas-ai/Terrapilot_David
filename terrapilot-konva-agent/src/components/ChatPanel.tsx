import { useEffect, useRef } from 'react'
import type { ChatMessage } from '../types/designState'

type Props = {
  messages: ChatMessage[]
  prompt: string
  samples: string[]
  isBusy: boolean
  onPromptChange: (value: string) => void
  onSend: () => void
}

export default function ChatPanel({
  messages,
  prompt,
  samples,
  isBusy,
  onPromptChange,
  onSend,
}: Props) {
  const endRef = useRef<HTMLDivElement>(null)
  useEffect(() => endRef.current?.scrollIntoView({ behavior: 'smooth' }), [messages])

  return (
    <section className="chat-panel">
      <div className="panel-heading">
        <span>Conversation</span>
        <h2>Shape agent</h2>
      </div>
      <div className="chat-history">
        {messages.map((message) => (
          <article className={`message ${message.role}`} key={message.id}>
            <small>{message.role === 'user' ? 'You' : 'TerraPilot'}</small>
            <p>{message.text}</p>
          </article>
        ))}
        <div ref={endRef} />
      </div>
      <div className="sample-prompts">
        {samples.map((sample) => (
          <button
            type="button"
            key={sample}
            onClick={() => onPromptChange(sample)}
            disabled={isBusy}
          >
            {sample}
          </button>
        ))}
      </div>
      <div className="composer">
        <textarea
          value={prompt}
          onChange={(event) => onPromptChange(event.target.value)}
          disabled={isBusy}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.shiftKey) {
              event.preventDefault()
              if (!isBusy) onSend()
            }
          }}
          rows={4}
          placeholder="Describe a site and building, or refine the current design…"
        />
        <button
          type="button"
          className={isBusy ? 'thinking-button' : undefined}
          onClick={onSend}
          disabled={!prompt.trim() || isBusy}
          aria-busy={isBusy}
        >
          {isBusy ? (
            <span className="thinking-label">
              Thinking
              <span className="thinking-dots" aria-hidden="true">
                <span />
                <span />
                <span />
              </span>
            </span>
          ) : 'Send'}
        </button>
      </div>
    </section>
  )
}
