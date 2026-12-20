import { useState, useRef, useEffect } from 'react'
import { ArrowLeft, Send } from 'lucide-react'
import { Link } from 'react-router-dom'
import { apiFetch } from '../api/client'


interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
}

export function Chat() {
  const [messages, setMessages] = useState<Message[]>([
    { id: '1', role: 'assistant', content: 'Hello. I am Aurevia, your AI wellness companion. I am here to listen and support you. How are you feeling today?' }
  ])
  const [input, setInput] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  const handleSend = async () => {
    if (!input.trim()) return
    
    const userMsg = input.trim()
    setInput('')
    setMessages(prev => [...prev, { id: Date.now().toString(), role: 'user', content: userMsg }])
    setIsLoading(true)

    try {
      const data = await apiFetch<{ reply: string }>('/chat', {
        method: 'POST',
        body: JSON.stringify({
          message: userMsg,
          history: messages.slice(1).map((m) => ({ role: m.role, content: m.content })),
        }),
      })
      setMessages(prev => [...prev, { id: Date.now().toString(), role: 'assistant', content: data.reply }])
    } catch {
      setMessages(prev => [...prev, { id: Date.now().toString(), role: 'assistant', content: 'I am sorry, I am having trouble connecting right now.' }])
    }
    
    setIsLoading(false)
  }

  return (
    <div className="min-h-screen bg-[var(--color-paper)] flex flex-col items-center py-6 px-4 md:py-10">
      <div className="w-full max-w-2xl flex flex-col h-[85vh] bg-white/70 rounded-3xl shadow-sm border border-[var(--color-border)] overflow-hidden backdrop-blur-sm">
        
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--color-border)] bg-white/40">
          <Link to="/" className="text-[var(--color-ink-soft)] hover:text-[var(--color-ink)] transition-colors">
            <ArrowLeft className="w-5 h-5" />
          </Link>
          <div className="text-center">
            <h1 className="font-display text-lg">AI Support Companion</h1>
            <p className="text-[10px] uppercase tracking-wider text-[var(--color-sage)] font-medium">Safe Space</p>
          </div>
          <div className="w-5" />
        </div>

        {/* Chat Area */}
        <div className="flex-1 overflow-y-auto p-6 flex flex-col gap-4">
          {messages.map(m => (
            <div key={m.id} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-[80%] rounded-2xl p-4 text-sm leading-relaxed ${m.role === 'user' ? 'bg-[var(--color-sage)] text-white' : 'bg-white border border-[var(--color-border)] text-[var(--color-ink)]'}`}>
                {m.content}
              </div>
            </div>
          ))}
          {isLoading && (
            <div className="flex justify-start">
              <div className="bg-white border border-[var(--color-border)] rounded-2xl p-4 text-sm text-[var(--color-ink-soft)]">
                Thinking...
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Input Area */}
        <div className="p-4 bg-white/40 border-t border-[var(--color-border)]">
          <div className="flex items-center gap-2 max-w-3xl mx-auto">
            <input
              type="text"
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && handleSend()}
              placeholder="Type a message..."
              className="flex-1 rounded-full border border-[var(--color-border)] bg-white px-5 py-3 text-sm focus:outline-none focus:border-[var(--color-sage)]"
            />
            <button
              onClick={handleSend}
              disabled={isLoading || !input.trim()}
              className="w-11 h-11 rounded-full bg-[var(--color-ink)] hover:bg-[var(--color-sage)] transition-colors flex items-center justify-center disabled:opacity-50"
            >
              <Send className="w-4 h-4 text-white ml-0.5" />
            </button>
          </div>
        </div>

      </div>
    </div>
  )
}
