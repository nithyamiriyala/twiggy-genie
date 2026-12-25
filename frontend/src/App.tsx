import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { AuthView } from './components/AuthView'
import { CartSidebar } from './components/CartSidebar'
import { OrderPreviewCard } from './components/OrderPreviewCard'
import { OrdersView } from './components/OrdersView'
import { PreferencesModal } from './components/PreferencesModal'
import { SafeMarkdown } from './components/SafeMarkdown'
import { ToolTrace } from './components/ToolTrace'
import { useVoice } from './hooks/useVoice'
import {
  ApiError,
  clearCart,
  fetchCart,
  fetchChatSession,
  fetchChatSessions,
  fetchMe,
  removeCartItem,
  setOnUnauthorized,
  streamChat,
  updateCartItemQty,
} from './lib/api'
import type {
  AuthResponse,
  Cart,
  ChatSessionSummary,
  ToolEvent,
  UiChatMessage,
  UserProfile,
} from './types/api'

const TOKEN_STORAGE_KEY = 'twiggy_genie_jwt'

const SUGGESTED_PROMPTS = [
  'Find top rated restaurants near me',
  'Order something spicy under ₹350 that arrives fast',
  'Show me safe dinner options and preview my order',
  'Check my current cart and delivery ETA',
]

export function App() {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_STORAGE_KEY))
  const [user, setUser] = useState<UserProfile | null>(null)
  const [authChecking, setAuthChecking] = useState(() => Boolean(localStorage.getItem(TOKEN_STORAGE_KEY)))
  const [sessionExpiredMsg, setSessionExpiredMsg] = useState<string | null>(null)

  const [activeTab, setActiveTab] = useState<'chat' | 'orders'>('chat')
  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const [mobileCartOpen, setMobileCartOpen] = useState(false)
  const [prefsOpen, setPrefsOpen] = useState(false)

  const [sessions, setSessions] = useState<ChatSessionSummary[]>([])
  const [currentSessionId, setCurrentSessionId] = useState<string | null>(null)
  const [pendingConfirmationId, setPendingConfirmationId] = useState<string | null>(null)
  const [extraConfirmationGranted, setExtraConfirmationGranted] = useState(false)
  const [effectiveBudget, setEffectiveBudget] = useState<number | null>(null)
  const [messages, setMessages] = useState<UiChatMessage[]>([])

  const [cart, setCart] = useState<Cart | null>(null)
  const [cartBusyDishId, setCartBusyDishId] = useState<string | null>(null)

  const [inputText, setInputText] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [chatError, setChatError] = useState<string | null>(null)
  const [lastFailedPrompt, setLastFailedPrompt] = useState<string | null>(null)

  const messagesEndRef = useRef<HTMLDivElement | null>(null)

  const handleLogout = useCallback((expiredMsg: string | null = null) => {
    localStorage.removeItem(TOKEN_STORAGE_KEY)
    setToken(null)
    setUser(null)
    setCart(null)
    setSessions([])
    setMessages([])
    setCurrentSessionId(null)
    setPendingConfirmationId(null)
    setExtraConfirmationGranted(false)
    setEffectiveBudget(null)
    setSessionExpiredMsg(expiredMsg)
  }, [])

  useEffect(() => {
    setOnUnauthorized(() => {
      handleLogout('Your session expired. Please log in again.')
    })
    return () => setOnUnauthorized(null)
  }, [handleLogout])

  const loadWorkspaceData = useCallback(async (authToken: string) => {
    const [me, currentCart, sessionList] = await Promise.all([
      fetchMe(authToken),
      fetchCart(authToken),
      fetchChatSessions(authToken),
    ])
    setUser(me)
    setCart(currentCart)
    setSessions(sessionList)
  }, [])

  useEffect(() => {
    if (!token) return
    let active = true
    Promise.all([fetchMe(token), fetchCart(token), fetchChatSessions(token)])
      .then(([me, currentCart, sessionList]) => {
        if (active) {
          setUser(me)
          setCart(currentCart)
          setSessions(sessionList)
        }
      })
      .catch(() => {
        if (active) handleLogout('Your session expired. Please log in again.')
      })
      .finally(() => {
        if (active) setAuthChecking(false)
      })
    return () => {
      active = false
    }
  }, [token, handleLogout])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, streaming])

  const refreshCartAndSessions = useCallback(async () => {
    if (!token) return
    try {
      const [c, s] = await Promise.all([fetchCart(token), fetchChatSessions(token)])
      setCart(c)
      setSessions(s)
    } catch {
      // handled by apiFetch on 401
    }
  }, [token])

  async function handleAuthenticated(auth: AuthResponse) {
    localStorage.setItem(TOKEN_STORAGE_KEY, auth.token)
    setSessionExpiredMsg(null)
    setToken(auth.token)
    setUser(auth.user)
    setActiveTab('chat')
    setMessages([])
    setCurrentSessionId(null)
    try {
      await loadWorkspaceData(auth.token)
    } catch {
      // handled cleanly
    }
  }

  async function openSession(sid: string) {
    if (!token) return
    setActiveTab('chat')
    setMobileNavOpen(false)
    setChatError(null)
    try {
      const detail = await fetchChatSession(token, sid)
      setCurrentSessionId(detail.id)
      setPendingConfirmationId(detail.pending_confirmation_id)
      setExtraConfirmationGranted(detail.extra_confirmation_granted)
      setEffectiveBudget(null)
      setMessages(
        detail.messages.map((m) => ({
          id: m.id,
          role: m.role,
          content: m.content,
          toolEvents: (m.tool_events ?? []).map((te) => ({
            tool: te.tool,
            arguments: te.arguments,
            result: te.result,
            status:
              te.result && te.result.ok === false ? 'error' : 'ok',
          })),
          preview: m.preview_data,
          order: m.order_data,
          createdAt: m.created_at,
        })),
      )
    } catch (err) {
      setChatError(err instanceof ApiError ? err.message : 'Unable to load conversation.')
    }
  }

  function startNewChat() {
    setActiveTab('chat')
    setCurrentSessionId(null)
    setPendingConfirmationId(null)
    setExtraConfirmationGranted(false)
    setEffectiveBudget(null)
    setMessages([])
    setChatError(null)
    setMobileNavOpen(false)
  }

  const voice = useVoice((transcript) => {
    setInputText(transcript)
  })
  const speakRef = useRef(voice.speak)
  useEffect(() => {
    speakRef.current = voice.speak
  }, [voice.speak])

  const sendMessage = useCallback(
    async (text: string) => {
      if (!token || streaming) return
      const clean = text.trim()
      if (!clean) return

      setActiveTab('chat')
      setChatError(null)
      setLastFailedPrompt(null)
      setInputText('')
      setStreaming(true)

      const userMsgId = `local-u-${Date.now()}`
      const assistantMsgId = `local-a-${Date.now()}`

      setMessages((prev) => [
        ...prev,
        { id: userMsgId, role: 'user', content: clean, toolEvents: [], preview: null, order: null },
        {
          id: assistantMsgId,
          role: 'assistant',
          content: '',
          toolEvents: [],
          preview: null,
          order: null,
          streaming: true,
        },
      ])

      const updateAssistant = (updater: (msg: UiChatMessage) => UiChatMessage) => {
        setMessages((prev) => prev.map((m) => (m.id === assistantMsgId ? updater(m) : m)))
      }

      try {
        await streamChat(
          token,
          { message: clean, session_id: currentSessionId },
          {
            onSession: (s) => {
              setCurrentSessionId(s.session_id)
              setPendingConfirmationId(s.pending_confirmation_id)
              setExtraConfirmationGranted(s.extra_confirmation_granted)
              if (s.effective_budget !== undefined) {
                setEffectiveBudget(s.effective_budget)
              }
            },
            onToolCall: (tc) => {
              updateAssistant((m) => ({
                ...m,
                toolEvents: [
                  ...m.toolEvents,
                  { tool: tc.tool, arguments: tc.arguments, status: 'running' },
                ],
              }))
            },
            onToolResult: (tr) => {
              const isOk = tr.result?.ok !== false
              const newEv: ToolEvent = {
                tool: tr.tool,
                arguments: tr.arguments,
                result: tr.result,
                status: isOk ? 'ok' : 'error',
              }
              updateAssistant((m) => {
                const copy = [...m.toolEvents]
                const runningIdx = copy.findIndex(
                  (e) => e.tool === tr.tool && e.status === 'running',
                )
                if (runningIdx >= 0) {
                  copy[runningIdx] = newEv
                } else {
                  copy.push(newEv)
                }
                return { ...m, toolEvents: copy }
              })
              if (
                isOk &&
                ['add_to_cart', 'update_cart', 'place_order'].includes(tr.tool)
              ) {
                setPendingConfirmationId(null)
                void fetchCart(token).then(setCart).catch(() => {})
              }
            },
            onPreview: (prev) => {
              setPendingConfirmationId(prev.confirmation_id)
              setExtraConfirmationGranted(prev.extra_confirmed)
              updateAssistant((m) => ({ ...m, preview: prev }))
            },
            onOrder: (ord) => {
              setPendingConfirmationId(null)
              setExtraConfirmationGranted(false)
              updateAssistant((m) => ({ ...m, order: ord }))
            },
            onMessage: (msg) => {
              setCurrentSessionId(msg.session_id)
              setPendingConfirmationId(msg.pending_confirmation_id)
              setExtraConfirmationGranted(msg.extra_confirmation_granted)
              if (msg.effective_budget !== undefined) {
                setEffectiveBudget(msg.effective_budget)
              }
              updateAssistant((m) => ({
                ...m,
                content: msg.reply,
                preview: msg.preview ?? m.preview,
                order: msg.order ?? m.order,
                streaming: false,
              }))
              speakRef.current(msg.reply)
            },
            onError: (err) => {
              setChatError(err.message)
              setLastFailedPrompt(clean)
              updateAssistant((m) => ({
                ...m,
                content: m.content || `Sorry, something went wrong: ${err.message}`,
                streaming: false,
                error: err.message,
              }))
            },
            onDone: () => {
              updateAssistant((m) => ({ ...m, streaming: false }))
            },
          },
        )
        await refreshCartAndSessions()
      } catch (err) {
        const msg = err instanceof ApiError ? err.message : 'Network error while contacting Genie.'
        setChatError(msg)
        setLastFailedPrompt(clean)
        updateAssistant((m) => ({
          ...m,
          content: m.content || msg,
          streaming: false,
          error: msg,
        }))
      } finally {
        setStreaming(false)
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [token, streaming, currentSessionId, refreshCartAndSessions],
  )

  async function handleCartQty(dishId: string, quantity: number) {
    if (!token) return
    setCartBusyDishId(dishId)
    try {
      const updated =
        quantity <= 0
          ? await removeCartItem(token, dishId)
          : await updateCartItemQty(token, dishId, quantity)
      setCart(updated)
      // Cart mutation invalidates pending confirmations on backend
      setPendingConfirmationId(null)
      setExtraConfirmationGranted(false)
    } catch (err) {
      setChatError(err instanceof ApiError ? err.message : 'Could not update cart.')
    } finally {
      setCartBusyDishId(null)
    }
  }

  async function handleClearCart() {
    if (!token) return
    setCartBusyDishId('ALL')
    try {
      const updated = await clearCart(token)
      setCart(updated)
      setPendingConfirmationId(null)
      setExtraConfirmationGranted(false)
    } finally {
      setCartBusyDishId(null)
    }
  }

  function handleFormSubmit(e: FormEvent) {
    e.preventDefault()
    void sendMessage(inputText)
  }

  if (authChecking) {
    return (
      <div className="min-h-screen bg-[#FFFBF5] flex items-center justify-center">
        <div className="text-center space-y-3">
          <div className="h-10 w-10 mx-auto rounded-2xl bg-[#F97316] animate-pulse" />
          <p className="text-sm font-semibold text-stone-600">Loading Twiggy Genie…</p>
        </div>
      </div>
    )
  }

  if (!token || !user) {
    return (
      <AuthView onAuthenticated={(a) => void handleAuthenticated(a)} sessionExpiredMessage={sessionExpiredMsg} />
    )
  }

  const sidebarContent = (
    <div className="flex flex-col h-full bg-[#1C1917] text-stone-100">
      <div className="p-5 border-b border-stone-800">
        <div className="flex items-center gap-2.5">
          <div className="h-9 w-9 rounded-xl bg-[#F97316] text-white font-extrabold flex items-center justify-center shadow-md shadow-orange-500/30">
            TG
          </div>
          <div>
            <h1 className="text-base font-extrabold tracking-tight text-white leading-none">
              Twiggy Genie
            </h1>
            <p className="text-[11px] text-stone-400 mt-1">Your cravings, one conversation away</p>
          </div>
        </div>

        <button
          type="button"
          onClick={startNewChat}
          className="mt-4 w-full rounded-xl bg-[#F97316] hover:bg-[#EA580C] text-white font-semibold py-2.5 text-xs transition-colors cursor-pointer"
        >
          + New Order Chat
        </button>
      </div>

      {/* Navigation */}
      <div className="px-3 py-3 space-y-1 border-b border-stone-800">
        <button
          type="button"
          onClick={() => {
            setActiveTab('chat')
            setMobileNavOpen(false)
          }}
          className={`w-full text-left rounded-xl px-3 py-2 text-xs font-semibold transition-colors cursor-pointer ${
            activeTab === 'chat'
              ? 'bg-stone-800 text-white'
              : 'text-stone-400 hover:text-white hover:bg-stone-800/50'
          }`}
        >
          Genie Chat
        </button>
        <button
          type="button"
          onClick={() => {
            setActiveTab('orders')
            setMobileNavOpen(false)
          }}
          className={`w-full text-left rounded-xl px-3 py-2 text-xs font-semibold transition-colors cursor-pointer ${
            activeTab === 'orders'
              ? 'bg-stone-800 text-white'
              : 'text-stone-400 hover:text-white hover:bg-stone-800/50'
          }`}
        >
          My Orders
        </button>
        <button
          type="button"
          onClick={() => {
            setPrefsOpen(true)
            setMobileNavOpen(false)
          }}
          className="w-full text-left rounded-xl px-3 py-2 text-xs font-semibold text-stone-400 hover:text-white hover:bg-stone-800/50 transition-colors cursor-pointer"
        >
          Preferences ({user.diet} · {user.city})
        </button>
      </div>

      {/* Conversation History */}
      <div className="flex-1 overflow-y-auto px-3 py-3">
        <p className="px-2 text-[10px] font-bold uppercase tracking-widest text-stone-500 mb-2">
          Recent Chats
        </p>
        {sessions.length === 0 ? (
          <p className="px-2 text-xs text-stone-500">No conversations yet.</p>
        ) : (
          <div className="space-y-1">
            {sessions.map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => void openSession(s.id)}
                className={`w-full text-left rounded-xl px-3 py-2 text-xs truncate transition-colors cursor-pointer ${
                  currentSessionId === s.id && activeTab === 'chat'
                    ? 'bg-orange-500/20 text-orange-200 border border-orange-500/30'
                    : 'text-stone-300 hover:bg-stone-800/60'
                }`}
                title={s.title}
              >
                {s.title}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* User Footer */}
      <div className="p-4 border-t border-stone-800 flex items-center justify-between gap-2">
        <div className="min-w-0">
          <p className="text-xs font-semibold text-white truncate">{user.full_name}</p>
          <p className="text-[11px] text-stone-400 truncate">{user.email}</p>
        </div>
        <button
          type="button"
          onClick={() => handleLogout(null)}
          className="rounded-lg border border-stone-700 hover:bg-stone-800 px-2.5 py-1.5 text-[11px] font-semibold text-stone-300 cursor-pointer shrink-0"
        >
          Log Out
        </button>
      </div>
    </div>
  )

  return (
    <div className="h-screen flex flex-col lg:flex-row bg-[#FFFBF5] overflow-hidden">
      {/* Mobile Top Bar */}
      <header className="lg:hidden flex items-center justify-between px-4 py-3 bg-[#1C1917] text-white shrink-0">
        <button
          type="button"
          onClick={() => setMobileNavOpen(true)}
          className="rounded-lg bg-stone-800 px-3 py-1.5 text-xs font-semibold cursor-pointer"
        >
          ☰ Menu
        </button>
        <span className="text-sm font-extrabold tracking-tight">Twiggy Genie</span>
        <button
          type="button"
          onClick={() => setMobileCartOpen(true)}
          className="rounded-lg bg-[#F97316] px-3 py-1.5 text-xs font-bold cursor-pointer"
        >
          Cart ({cart?.item_count ?? 0})
        </button>
      </header>

      {/* Desktop Left Sidebar */}
      <aside className="hidden lg:block w-68 shrink-0 h-full">{sidebarContent}</aside>

      {/* Mobile Left Drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div className="w-72 h-full">{sidebarContent}</div>
          <div className="flex-1 bg-black/50" onClick={() => setMobileNavOpen(false)} />
        </div>
      )}

      {/* Center Panel */}
      <main className="flex-1 flex flex-col min-w-0 h-full">
        {activeTab === 'orders' ? (
          <OrdersView token={token} onBackToChat={() => setActiveTab('chat')} />
        ) : (
          <>
            {/* Top Status Bar */}
            <div className="hidden lg:flex items-center justify-between px-6 py-3.5 bg-white/80 backdrop-blur-xs border-b border-stone-200/70">
              <div>
                <h2 className="text-sm font-bold text-[#1C1917]">
                  Hi {user.full_name.split(' ')[0]}, what are you craving in {user.city}?
                </h2>
                <p className="text-xs text-stone-500">
                  Enforcing <span className="font-semibold uppercase">{user.diet}</span>
                  {user.allergens.length > 0 ? ` · Avoiding ${user.allergens.join(', ')}` : ''}
                  {(effectiveBudget ?? user.budget) !== null
                    ? ` · Budget ₹${effectiveBudget ?? user.budget}`
                    : ''}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => voice.setTtsEnabled(!voice.ttsEnabled)}
                  className={`rounded-xl border px-3 py-1.5 text-xs font-semibold cursor-pointer ${
                    voice.ttsEnabled
                      ? 'border-[#F97316] bg-orange-50 text-[#EA580C]'
                      : 'border-stone-200 text-stone-600'
                  }`}
                >
                  {voice.ttsEnabled ? '🔊 Voice Replies On' : '🔇 Voice Replies Off'}
                </button>
              </div>
            </div>

            {/* Messages Area */}
            <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-6 space-y-5">
              {messages.length === 0 && (
                <div className="max-w-2xl mx-auto py-8 text-center space-y-6 animate-fade-slide">
                  <div className="inline-flex h-16 w-16 rounded-3xl bg-gradient-to-br from-[#F97316] to-[#EA580C] text-white text-2xl font-extrabold items-center justify-center shadow-lg shadow-orange-500/25">
                    TG
                  </div>
                  <div>
                    <h2 className="text-2xl sm:text-3xl font-extrabold text-[#1C1917]">
                      Your cravings, one conversation away.
                    </h2>
                    <p className="mt-2 text-sm text-stone-600 max-w-md mx-auto">
                      Ask Genie for dishes in {user.city}. Every suggestion respects your{' '}
                      <span className="font-semibold">{user.diet}</span> diet and avoids your
                      allergens automatically.
                    </p>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-left">
                    {SUGGESTED_PROMPTS.map((prompt) => (
                      <button
                        key={prompt}
                        type="button"
                        onClick={() => void sendMessage(prompt)}
                        className="rounded-2xl border border-stone-200 bg-white hover:border-[#F97316] hover:bg-orange-50/40 p-3.5 text-xs font-semibold text-stone-700 transition-all shadow-xs cursor-pointer"
                      >
                        “{prompt}”
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <div className="max-w-3xl mx-auto space-y-5">
                {messages.map((msg) => (
                  <div
                    key={msg.id}
                    className={`flex flex-col ${
                      msg.role === 'user' ? 'items-end' : 'items-start'
                    } animate-fade-slide`}
                  >
                    <div
                      className={`max-w-[92%] sm:max-w-[85%] rounded-3xl px-4 py-3 text-sm leading-relaxed ${
                        msg.role === 'user'
                          ? 'bg-[#1C1917] text-white rounded-br-md'
                          : 'bg-white border border-stone-200/80 text-[#1C1917] rounded-bl-md shadow-xs'
                      }`}
                    >
                      {msg.role === 'assistant' && msg.toolEvents.length > 0 && (
                        <ToolTrace
                          events={msg.toolEvents}
                          onQuickBrowseMenu={(rid, rname) =>
                            void sendMessage(`Show me the safe menu for ${rname} (${rid}).`)
                          }
                          onQuickAddDish={(did, dname) =>
                            void sendMessage(`Add 1 ${dname} (${did}) to my cart.`)
                          }
                        />
                      )}

                      {msg.content ? (
                        msg.role === 'assistant' ? (
                          <SafeMarkdown content={msg.content} />
                        ) : (
                          <div className="whitespace-pre-wrap">{msg.content}</div>
                        )
                      ) : msg.streaming ? (
                        <div className="flex items-center gap-2 text-xs text-stone-500 py-1">
                          <span className="h-2 w-2 rounded-full bg-[#F97316] animate-ping" />
                          Genie is thinking and checking tools…
                        </div>
                      ) : null}

                      {msg.preview && (
                        <OrderPreviewCard
                          preview={msg.preview}
                          isActive={
                            pendingConfirmationId !== null &&
                            msg.preview.confirmation_id === pendingConfirmationId &&
                            !msg.order
                          }
                          isHighValueFirstApproved={extraConfirmationGranted}
                          disabled={streaming}
                          onConfirm={() => {
                            const approvalText =
                              msg.preview?.requires_extra_confirmation && extraConfirmationGranted
                                ? 'Yes, I confirm this high-value order. Please place the order now.'
                                : 'Yes, confirm and place this order.'
                            void sendMessage(approvalText)
                          }}
                          onCancelPreview={() =>
                            void sendMessage('Wait, let me edit my cart before ordering.')
                          }
                        />
                      )}

                      {msg.order && (
                        <div className="mt-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs text-emerald-900 space-y-1">
                          <div className="flex items-center justify-between font-bold">
                            <span>Order Placed! ({msg.order.status})</span>
                            <span>₹{msg.order.total_amount}</span>
                          </div>
                          <p className="font-mono text-[11px] text-emerald-700">
                            {msg.order.id} · ETA ~{msg.order.eta_minutes} mins
                          </p>
                          <button
                            type="button"
                            onClick={() => setActiveTab('orders')}
                            className="mt-1 inline-block font-bold text-emerald-800 underline cursor-pointer"
                          >
                            Track Order →
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                ))}
                <div ref={messagesEndRef} />
              </div>
            </div>

            {/* Error Banner */}
            {(chatError || voice.voiceError) && (
              <div className="px-4 sm:px-6 pb-2">
                <div className="max-w-3xl mx-auto rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2 text-xs text-rose-700 flex items-center justify-between gap-2">
                  <span>{chatError ?? voice.voiceError}</span>
                  {lastFailedPrompt && (
                    <button
                      type="button"
                      onClick={() => void sendMessage(lastFailedPrompt)}
                      className="font-bold underline cursor-pointer shrink-0"
                    >
                      Retry
                    </button>
                  )}
                </div>
              </div>
            )}

            {/* Chat Composer */}
            <form
              onSubmit={handleFormSubmit}
              className="p-4 sm:px-6 bg-white border-t border-stone-200/80"
            >
              <div className="max-w-3xl mx-auto flex items-center gap-2">
                {voice.supported && (
                  <div className="flex items-center gap-1 shrink-0">
                    <select
                      aria-label="Voice language"
                      value={voice.lang}
                      onChange={(e) => voice.setLang(e.target.value as 'en-IN' | 'hi-IN')}
                      className="rounded-xl border border-stone-200 bg-stone-50 px-2 py-2.5 text-xs font-semibold text-stone-700"
                    >
                      <option value="en-IN">EN</option>
                      <option value="hi-IN">HI</option>
                    </select>
                    <button
                      type="button"
                      onClick={voice.listening ? voice.stopListening : voice.startListening}
                      className={`rounded-xl px-3 py-2.5 text-xs font-bold transition-all cursor-pointer ${
                        voice.listening
                          ? 'bg-rose-600 text-white animate-pulse'
                          : 'bg-stone-100 hover:bg-stone-200 text-stone-700'
                      }`}
                      title="Voice ordering (English / Hindi)"
                    >
                      {voice.listening ? 'Stop' : '🎙️'}
                    </button>
                  </div>
                )}

                <input
                  type="text"
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  placeholder="Ask Genie for food, edits, or order status…"
                  disabled={streaming}
                  className="flex-1 rounded-2xl border border-stone-200 bg-[#FFFBF5] px-4 py-2.5 text-sm focus:border-[#F97316] focus:bg-white focus:outline-none focus:ring-2 focus:ring-orange-500/20 disabled:opacity-60"
                />

                <button
                  type="submit"
                  disabled={streaming || !inputText.trim()}
                  className="rounded-2xl bg-[#F97316] hover:bg-[#EA580C] disabled:opacity-50 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-orange-500/20 transition-all cursor-pointer shrink-0"
                >
                  {streaming ? 'Sending…' : 'Send'}
                </button>
              </div>
            </form>
          </>
        )}
      </main>

      {/* Desktop Right Cart Sidebar */}
      <aside className="hidden lg:block w-80 shrink-0 h-full border-l border-stone-200/80">
        <CartSidebar
          cart={cart}
          user={user}
          effectiveBudget={effectiveBudget}
          busyDishId={cartBusyDishId}
          onUpdateQty={(did, q) => void handleCartQty(did, q)}
          onRemoveItem={(did) => void handleCartQty(did, 0)}
          onClearCart={() => void handleClearCart()}
          onRequestPreview={() =>
            void sendMessage('Please preview my current cart so I can review and confirm.')
          }
          chatBusy={streaming}
        />
      </aside>

      {/* Mobile Cart Drawer */}
      {mobileCartOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex justify-end">
          <div className="flex-1 bg-black/50" onClick={() => setMobileCartOpen(false)} />
          <div className="w-80 max-w-[85vw] h-full shadow-2xl">
            <CartSidebar
              cart={cart}
              user={user}
              effectiveBudget={effectiveBudget}
              busyDishId={cartBusyDishId}
              onUpdateQty={(did, q) => void handleCartQty(did, q)}
              onRemoveItem={(did) => void handleCartQty(did, 0)}
              onClearCart={() => void handleClearCart()}
              onRequestPreview={() => {
                setMobileCartOpen(false)
                void sendMessage('Please preview my current cart so I can review and confirm.')
              }}
              chatBusy={streaming}
            />
          </div>
        </div>
      )}

      {/* Preferences Modal */}
      {prefsOpen && (
        <PreferencesModal
          user={user}
          token={token}
          onSaved={(updated) => {
            setUser(updated)
            setPendingConfirmationId(null)
            setExtraConfirmationGranted(false)
            void fetchCart(token).then(setCart).catch(() => {})
          }}
          onClose={() => setPrefsOpen(false)}
        />
      )}
    </div>
  )
}

export default App
