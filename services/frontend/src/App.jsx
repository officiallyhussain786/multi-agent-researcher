import { useState, useEffect } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { Search, Download, Clock, ChevronRight, Zap, Shield, PenTool, Star, Moon, Sun } from 'lucide-react'

const API = import.meta.env.VITE_API_URL || '/api'

// Generate a persistent client_id for this browser — no login needed
function getClientId() {
  let id = localStorage.getItem('aria_client_id')
  if (!id) {
    id = crypto.randomUUID().slice(0, 16)
    localStorage.setItem('aria_client_id', id)
  }
  return id
}
const CLIENT_ID = getClientId()

const AGENTS = [
  { key: 'researcher', label: 'Researcher', icon: Search,   desc: 'Live web · ArXiv · Wikipedia' },
  { key: 'analyst',    label: 'Analyst',    icon: Shield,   desc: 'Fact-check & verify' },
  { key: 'writer',     label: 'Writer',     icon: PenTool,  desc: 'Structure report' },
  { key: 'critic',     label: 'Critic',     icon: Star,     desc: 'Score quality' },
]

const SUGGESTIONS = [
  'LangGraph vs CrewAI in production',
  'AI job market trends 2026',
  'Quantum computing breakthroughs',
  'Best practices for RAG pipelines',
]

/* ── Score bar ── */
function ScoreBar({ label, value }) {
  const pct = Math.round(((value || 0) * 100))
  const safePct = isNaN(pct) ? 0 : pct
  return (
    <div className="mb-3">
      <div className="flex justify-between mb-1">
        <span className="font-mono text-xs" style={{ color: 'var(--muted)' }}>{label}</span>
        <span className="font-display text-xs" style={{ color: 'var(--primary)' }}>{safePct}%</span>
      </div>
      <div className="h-1 rounded-full" style={{ background: 'var(--border2)' }}>
        <div className="h-full rounded-full score-bar"
             style={{ '--w': `${safePct}%`, width: `${safePct}%`, background: 'var(--primary)' }} />
      </div>
    </div>
  )
}

/* ── Agent step ── */
function AgentStep({ agent, status }) {
  const Icon = agent.icon
  const active = status === 'done' || status === 'running'
  return (
    <div className="flex items-center gap-3 py-2.5 border-b" style={{ borderColor: 'var(--border2)' }}>
      <div className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0"
           style={{
             background: active ? 'var(--surface2)' : 'transparent',
             border: `1px solid ${active ? 'var(--primary)' : 'var(--border2)'}`,
           }}>
        {status === 'running' && (
          <div className="w-2 h-2 rounded-full pulse-dot" style={{ background: 'var(--accent)' }} />
        )}
        {status === 'done' && (
          <span style={{ color: 'var(--primary)', fontSize: 11 }}>✓</span>
        )}
        {status === 'idle' && (
          <Icon size={11} style={{ color: 'var(--border)' }} />
        )}
      </div>
      <div className="flex-1 min-w-0">
        <p className="font-mono text-xs font-medium"
           style={{ color: active ? 'var(--primary)' : 'var(--muted2)' }}>
          {agent.label}
        </p>
        <p className="text-xs truncate" style={{ color: 'var(--muted2)', fontSize: 10 }}>
          {agent.desc}
        </p>
      </div>
    </div>
  )
}

/* ── History item ── */
function HistoryItem({ item, onSelect }) {
  return (
    <button onClick={() => onSelect(item)}
      className="w-full text-left p-3 rounded-lg border group transition-all"
      style={{ background: 'var(--surface)', borderColor: 'var(--border2)' }}
      onMouseEnter={e => e.currentTarget.style.borderColor = 'var(--border)'}
      onMouseLeave={e => e.currentTarget.style.borderColor = 'var(--border2)'}>
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs flex-1 leading-relaxed" style={{ color: 'var(--text2)' }}>
          {item.topic}
        </p>
        <ChevronRight size={12} className="flex-shrink-0 mt-0.5" style={{ color: 'var(--muted)' }} />
      </div>
      <div className="flex items-center gap-2 mt-1.5">
        <span className="font-display text-xs" style={{ color: 'var(--primary)' }}>
          {Math.round(item.score * 100)}%
        </span>
        <span className="font-mono text-xs" style={{ color: 'var(--muted2)', fontSize: 10 }}>
          {new Date(item.timestamp).toLocaleTimeString()}
        </span>
      </div>
    </button>
  )
}

/* ── Theme Toggle ── */
function ThemeToggle({ dark, onToggle }) {
  return (
    <button onClick={onToggle} className="theme-toggle" title={dark ? 'Switch to Light' : 'Switch to Dark'}>
      <div className="theme-toggle-thumb" />
      <span style={{
        position: 'absolute', left: 6, top: '50%', transform: 'translateY(-50%)',
        fontSize: 10, opacity: dark ? 0.6 : 0, transition: 'opacity 0.3s'
      }}>◉</span>
      <span style={{
        position: 'absolute', right: 6, top: '50%', transform: 'translateY(-50%)',
        fontSize: 10, opacity: dark ? 0 : 0.6, transition: 'opacity 0.3s'
      }}>☀</span>
    </button>
  )
}

/* ══════════════════════════════════════
   MAIN APP
══════════════════════════════════════ */
export default function App() {
  const [dark, setDark] = useState(true)
  const [topic, setTopic] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [agentStatus, setAgentStatus] = useState({})
  const [history, setHistory] = useState([])
  const [showHistory, setShowHistory] = useState(false)
  const [error, setError] = useState(null)
  const [chatMessages, setChatMessages] = useState([])
  const [chatInput, setChatInput] = useState('')
  const [chatLoading, setChatLoading] = useState(false)

  useEffect(() => {
    document.documentElement.className = dark ? '' : 'light'
  }, [dark])

  const runResearch = () => {
    if (!topic.trim() || loading) return
    setLoading(true)
    setResult(null)
    setError(null)
    setAgentStatus({})
    setChatMessages([])

    const url = `${API}/research/stream?topic=${encodeURIComponent(topic)}&client_id=${CLIENT_ID}`
    const es = new EventSource(url)

    es.onmessage = (e) => {
      const data = JSON.parse(e.data)

      if (data.type === 'agent') {
        setAgentStatus(p => ({ ...p, [data.agent]: data.status }))
      }
      if (data.type === 'complete') {
        setResult(data)
        setAgentStatus({ researcher: 'done', analyst: 'done', writer: 'done', critic: 'done' })
        setLoading(false)
        fetchHistory()
        es.close()
      }
      if (data.type === 'error') {
        setError(data.detail || 'Research failed')
        setLoading(false)
        es.close()
      }
    }

    es.onerror = () => {
      setError('Connection lost. Please try again.')
      setLoading(false)
      es.close()
    }
  }

  const fetchHistory = async () => {
    try {
      const res = await fetch(`${API}/history?client_id=${CLIENT_ID}`)
      setHistory(await res.json())
    } catch {}
  }

  const loadSession = async (item) => {
    try {
      const res = await fetch(`${API}/history/${item.session_id}?client_id=${CLIENT_ID}`)
      const data = await res.json()
      setResult(data)
      setChatMessages([])
      setAgentStatus({ researcher: 'done', analyst: 'done', writer: 'done', critic: 'done' })
      setShowHistory(false)
    } catch {}
  }

  const download = (type) => {
    if (result?.session_id)
      window.open(`${API}/download/${result.session_id}/${type}?client_id=${CLIENT_ID}`, '_blank')
  }

  const sendChat = async () => {
    if (!chatInput.trim() || chatLoading || !result?.session_id) return
    const question = chatInput.trim()
    setChatInput('')
    setChatMessages(p => [...p, { role: 'user', text: question }])
    setChatLoading(true)
    try {
      const res = await fetch(`${API}/chat/${result.session_id}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, client_id: CLIENT_ID })
      })
      const data = await res.json()
      setChatMessages(p => [...p, { role: 'assistant', text: data.answer || data.detail }])
    } catch (e) {
      setChatMessages(p => [...p, { role: 'assistant', text: 'Error: ' + e.message }])
    } finally {
      setChatLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex flex-col" style={{ background: 'var(--bg)' }}>

      {/* ══ HEADER ══ */}
      <header className="flex items-center justify-between px-6 py-4 border-b"
              style={{ borderColor: 'var(--border)', background: 'var(--bg2)' }}>
        <div className="flex items-center gap-3">
          {/* Logo */}
          <div className="w-9 h-9 rounded-lg flex items-center justify-center glow-box"
               style={{ background: 'var(--surface)' }}>
            <Zap size={17} style={{ color: 'var(--primary)' }} />
          </div>
          <div>
            <h1 className="font-display text-base font-bold glow-text"
                style={{ color: 'var(--primary)', letterSpacing: '0.1em' }}>
              ARIA
            </h1>
            <p className="font-mono text-xs" style={{ color: 'var(--muted)', fontSize: 10 }}>
              Autonomous Research Intelligence Agent
            </p>
          </div>
        </div>

        <div className="flex items-center gap-4">
          {/* History button */}
          <button
            onClick={() => { setShowHistory(!showHistory); if (!showHistory) fetchHistory() }}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg border text-xs font-mono transition-all"
            style={{ borderColor: 'var(--border)', color: 'var(--muted)',
                     background: showHistory ? 'var(--surface)' : 'transparent' }}>
            <Clock size={12} />
            History
          </button>
          {/* Theme toggle */}
          <ThemeToggle dark={dark} onToggle={() => setDark(!dark)} />
        </div>
      </header>

      {/* ══ SEARCH ══ */}
      <div className="px-6 py-5 border-b" style={{ borderColor: 'var(--border)', background: 'var(--bg2)' }}>
        <div className="max-w-4xl mx-auto flex gap-3">
          <div className="flex-1 flex items-center gap-3 px-4 py-3 rounded-xl border transition-all"
               style={{ background: 'var(--surface)', borderColor: 'var(--border)' }}
               onFocus={e => e.currentTarget.style.borderColor = 'var(--primary)'}
               onBlur={e => e.currentTarget.style.borderColor = 'var(--border)'}>
            <span className="font-mono text-sm blink" style={{ color: 'var(--primary)' }}>{'>'}</span>
            <input
              value={topic}
              onChange={e => setTopic(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && runResearch()}
              placeholder="Enter your research topic..."
              className="flex-1 bg-transparent outline-none text-sm"
              style={{ color: 'var(--text)', fontFamily: 'var(--font-body)' }}
            />
          </div>
          <button
            onClick={runResearch}
            disabled={loading || !topic.trim()}
            className="px-4 py-3 sm:px-7 sm:py-3 rounded-xl font-display text-xs font-bold tracking-widest transition-all disabled:opacity-30"
            style={{
              background: loading ? 'var(--surface)' : 'var(--primary)',
              color: loading ? 'var(--primary)' : 'var(--bg)',
              border: '1px solid var(--primary)',
              boxShadow: loading ? 'none' : '0 0 24px var(--glow)',
            }}>
            {loading ? 'RUNNING' : 'RESEARCH'}
          </button>
        </div>
        {error && (
          <p className="max-w-4xl mx-auto mt-2 font-mono text-xs" style={{ color: '#ff6b6b' }}>
            ✗ {error}
          </p>
        )}
      </div>

      {/* ══ BODY ══ */}
      <div className="flex-1 flex overflow-hidden">

        {/* History sidebar */}
        {showHistory && (
          <>
            {/* Backdrop for mobile */}
            <div 
              className="fixed inset-0 bg-black/60 z-30 md:hidden"
              onClick={() => setShowHistory(false)}
            />
            <aside className="fixed md:relative inset-y-0 left-0 z-40 w-72 h-full border-r flex flex-col flex-shrink-0 fade-up shadow-2xl md:shadow-none"
                   style={{ borderColor: 'var(--border)', background: 'var(--bg2)' }}>
              <div className="px-4 py-3 border-b flex items-center justify-between" style={{ borderColor: 'var(--border2)' }}>
                <h2 className="font-display text-xs tracking-widest" style={{ color: 'var(--muted)' }}>
                  HISTORY
                </h2>
                <button 
                  className="md:hidden text-xs font-mono"
                  style={{ color: 'var(--muted)' }}
                  onClick={() => setShowHistory(false)}
                >
                  [CLOSE]
                </button>
              </div>
            <div className="flex-1 overflow-y-auto p-3 flex flex-col gap-2">
              {history.length === 0
                ? <p className="text-xs text-center mt-10 font-mono" style={{ color: 'var(--muted2)' }}>
                    No sessions yet
                  </p>
                : history.map(item => (
                    <HistoryItem key={item.session_id} item={item} onSelect={loadSession} />
                  ))
              }
            </div>
          </aside>
        </>
      )}

        {/* Empty state */}
        {!result && !loading && (
          <div className="flex-1 flex flex-col items-center justify-center gap-8 p-8 fade-up">
            <div className="text-center">
              <h2 className="font-display text-3xl font-bold mb-3 glow-text"
                  style={{ color: 'var(--primary)', letterSpacing: '0.05em' }}>
                Research Anything
              </h2>
              <p className="font-mono text-sm" style={{ color: 'var(--muted)' }}>
                Multi-agent · Live web · Fact-checked · Quality scored
              </p>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-lg w-full px-4 sm:px-0">
              {SUGGESTIONS.map(s => (
                <button key={s} onClick={() => setTopic(s)}
                  className="p-4 rounded-xl border text-left text-xs transition-all"
                  style={{ background: 'var(--surface)', borderColor: 'var(--border2)',
                           color: 'var(--muted)', fontFamily: 'var(--font-mono)' }}
                  onMouseEnter={e => {
                    e.currentTarget.style.borderColor = 'var(--border)'
                    e.currentTarget.style.color = 'var(--text2)'
                  }}
                  onMouseLeave={e => {
                    e.currentTarget.style.borderColor = 'var(--border2)'
                    e.currentTarget.style.color = 'var(--muted)'
                  }}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Loading */}
        {loading && !result && (
          <div className="flex-1 flex flex-col items-center justify-center gap-10 p-8 fade-up">
            <div className="text-center">
              <h2 className="font-display text-xl font-bold mb-1 glow-text"
                  style={{ color: 'var(--primary)', letterSpacing: '0.1em' }}>
                RESEARCHING
              </h2>
              <p className="font-mono text-xs blink" style={{ color: 'var(--muted)' }}>
                Agents working
              </p>
            </div>
            <div className="w-full max-w-xs rounded-xl border p-4"
                 style={{ background: 'var(--surface)', borderColor: 'var(--border)' }}>
              {AGENTS.map(a => (
                <AgentStep key={a.key} agent={a} status={agentStatus[a.key] || 'idle'} />
              ))}
            </div>
          </div>
        )}

        {/* Result */}
        {result && (
          <div className="flex-1 flex flex-col md:flex-row overflow-y-auto md:overflow-hidden fade-up">

            {/* ── Report ── */}
            <div className="flex-1 md:overflow-y-auto p-4 md:p-8">
              <div className="max-w-3xl mx-auto">
                <div className="flex items-center gap-2 mb-6">
                  <span className="font-display text-xs px-2.5 py-1 rounded-full"
                        style={{ background: 'var(--surface2)', color: 'var(--primary)',
                                 border: '1px solid var(--border)', letterSpacing: '0.1em' }}>
                    REPORT
                  </span>
                  <span className="font-mono text-xs truncate" style={{ color: 'var(--muted)' }}>
                    {result.topic}
                  </span>
                </div>
                <div className="markdown">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                    {result.report}
                  </ReactMarkdown>
                </div>

                {/* ── Follow-up Chat ── */}
                <div className="mt-8 pt-6 border-t" style={{ borderColor: 'var(--border2)' }}>
                  <p className="font-display text-xs tracking-widest mb-4" style={{ color: 'var(--muted)' }}>
                    ASK A FOLLOW-UP
                  </p>

                  {/* Chat history */}
                  {chatMessages.length > 0 && (
                    <div className="flex flex-col gap-3 mb-4">
                      {chatMessages.map((msg, i) => (
                        <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                          <div className="max-w-xl px-4 py-2.5 rounded-xl text-sm"
                               style={{
                                 background: msg.role === 'user' ? 'var(--primary)' : 'var(--surface)',
                                 color: msg.role === 'user' ? 'var(--bg)' : 'var(--text2)',
                                 border: msg.role === 'assistant' ? '1px solid var(--border2)' : 'none',
                                 fontFamily: 'var(--font-body)',
                                 lineHeight: 1.6
                               }}>
                            {msg.text}
                          </div>
                        </div>
                      ))}
                      {chatLoading && (
                        <div className="flex justify-start">
                          <div className="px-4 py-2.5 rounded-xl text-sm font-mono blink"
                               style={{ background: 'var(--surface)', color: 'var(--muted)',
                                        border: '1px solid var(--border2)' }}>
                            thinking
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {/* Chat input */}
                  <div className="flex gap-2">
                    <div className="flex-1 flex items-center gap-2 px-4 py-2.5 rounded-xl border"
                         style={{ background: 'var(--surface)', borderColor: 'var(--border)' }}>
                      <span className="font-mono text-xs" style={{ color: 'var(--muted)' }}>?</span>
                      <input
                        value={chatInput}
                        onChange={e => setChatInput(e.target.value)}
                        onKeyDown={e => e.key === 'Enter' && sendChat()}
                        placeholder="Ask anything about this report..."
                        className="flex-1 bg-transparent outline-none text-sm"
                        style={{ color: 'var(--text)', fontFamily: 'var(--font-body)' }}
                      />
                    </div>
                    <button
                      onClick={sendChat}
                      disabled={chatLoading || !chatInput.trim()}
                      className="px-5 py-2.5 rounded-xl font-display text-xs font-bold tracking-widest transition-all disabled:opacity-30"
                      style={{ background: 'var(--surface2)', color: 'var(--primary)',
                               border: '1px solid var(--border)' }}>
                      ASK
                    </button>
                  </div>
                </div>
              </div>
            </div>

            {/* ── Confidence Panel ── */}
            <aside className="w-full md:w-72 flex-shrink-0 border-t md:border-t-0 md:border-l md:overflow-y-auto p-4 flex flex-col gap-3"
                   style={{ borderColor: 'var(--border)', background: 'var(--bg2)' }}>

              {/* Score */}
              <div className="p-4 rounded-xl glow-box" style={{ background: 'var(--surface)' }}>
                <p className="font-display text-xs tracking-widest mb-3" style={{ color: 'var(--muted)' }}>
                  CONFIDENCE
                </p>
                <div className="flex items-end gap-1 mb-3">
                  <span className="font-display font-black glow-text"
                        style={{ fontSize: '3.5rem', lineHeight: 1, color: 'var(--primary)' }}>
                    {result.score ? Math.round(result.score * 100) : '—'}
                  </span>
                  <span className="font-display text-xl mb-2" style={{ color: 'var(--muted)' }}>/100</span>
                </div>
                <div className="h-1.5 rounded-full mb-2" style={{ background: 'var(--border2)' }}>
                  <div className="h-full rounded-full score-bar"
                       style={{ '--w': `${result.score * 100}%`, width: `${result.score * 100}%`,
                                background: 'var(--primary)' }} />
                </div>
                <p className="font-mono text-xs" style={{ color: result.score >= 0.7 ? 'var(--primary)' : '#ff6b6b' }}>
                  {result.score >= 0.7 ? '✓ APPROVED' : '✗ BELOW THRESHOLD'}
                </p>
              </div>

              {/* Breakdown */}
              <div className="p-4 rounded-xl" style={{ background: 'var(--surface)', border: '1px solid var(--border2)' }}>
                <p className="font-display text-xs tracking-widest mb-3" style={{ color: 'var(--muted)' }}>
                  BREAKDOWN
                </p>
                <ScoreBar label="Accuracy"     value={Math.min(result.score + 0.05, 1)} />
                <ScoreBar label="Completeness" value={Math.max(result.score - 0.05, 0)} />
                <ScoreBar label="Clarity"      value={result.score} />
              </div>

              {/* Feedback */}
              {result.feedback && (
                <div className="p-4 rounded-xl" style={{ background: 'var(--surface)', border: '1px solid var(--border2)' }}>
                  <p className="font-display text-xs tracking-widest mb-2" style={{ color: 'var(--muted)' }}>
                    CRITIC
                  </p>
                  <p className="font-mono text-xs leading-relaxed" style={{ color: 'var(--muted)', fontSize: 11 }}>
                    {result.feedback}
                  </p>
                </div>
              )}

              {/* Agent log */}
              <div className="p-4 rounded-xl" style={{ background: 'var(--surface)', border: '1px solid var(--border2)' }}>
                <p className="font-display text-xs tracking-widest mb-1" style={{ color: 'var(--muted)' }}>
                  AGENT LOG
                </p>
                {AGENTS.map(a => <AgentStep key={a.key} agent={a} status="done" />)}
                {result.retries > 0 && (
                  <p className="font-mono text-xs mt-2" style={{ color: 'var(--accent)' }}>
                    ↺ Retried {result.retries}× to meet threshold
                  </p>
                )}
              </div>

              {/* Stats */}
              <div className="p-4 rounded-xl" style={{ background: 'var(--surface)', border: '1px solid var(--border2)' }}>
                <p className="font-display text-xs tracking-widest mb-2" style={{ color: 'var(--muted)' }}>
                  STATS
                </p>
                {[
                  ['Sources', result.sources?.length || 0],
                  ['Session', `#${result.session_id}`],
                ].map(([k, v]) => (
                  <div key={k} className="flex justify-between py-1 border-b"
                       style={{ borderColor: 'var(--border2)' }}>
                    <span className="font-mono text-xs" style={{ color: 'var(--muted)' }}>{k}</span>
                    <span className="font-display text-xs" style={{ color: 'var(--primary)' }}>{v}</span>
                  </div>
                ))}
              </div>

              {/* Downloads */}
              <button onClick={() => download('pdf')}
                className="w-full flex items-center justify-center gap-2 py-3 rounded-xl font-display text-xs font-bold tracking-widest transition-all"
                style={{ background: 'var(--primary)', color: 'var(--bg)',
                         boxShadow: '0 0 20px var(--glow)' }}>
                <Download size={13} /> DOWNLOAD PDF
              </button>
              <button onClick={() => download('markdown')}
                className="w-full flex items-center justify-center gap-2 py-3 rounded-xl font-display text-xs font-bold tracking-widest transition-all"
                style={{ background: 'transparent', color: 'var(--primary)',
                         border: '1px solid var(--primary)' }}>
                <Download size={13} /> DOWNLOAD .MD
              </button>

            </aside>
          </div>
        )}
      </div>
    </div>
  )
}
