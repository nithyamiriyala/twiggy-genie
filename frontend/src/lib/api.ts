import type {
  AuthResponse,
  Cart,
  ChatSessionDetail,
  ChatSessionSummary,
  DietType,
  Order,
  OrderPreview,
  UserProfile,
} from '../types/api'

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

export class ApiError extends Error {
  status: number
  code: string
  details: Record<string, unknown>

  constructor(
    message: string,
    status: number,
    code = 'API_ERROR',
    details: Record<string, unknown> = {},
  ) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
  }
}

let onUnauthorizedHandler: (() => void) | null = null

export function setOnUnauthorized(handler: (() => void) | null) {
  onUnauthorizedHandler = handler
}

async function parseErrorResponse(response: Response): Promise<ApiError> {
  try {
    const body = await response.json()
    if (body?.error?.message) {
      return new ApiError(
        String(body.error.message),
        response.status,
        String(body.error.code ?? 'ERROR'),
        (body.error.details as Record<string, unknown>) ?? {},
      )
    }
    if (typeof body?.detail === 'string') {
      return new ApiError(body.detail, response.status)
    }
    if (body?.detail?.message) {
      return new ApiError(
        String(body.detail.message),
        response.status,
        String(body.detail.code ?? 'ERROR'),
      )
    }
    if (Array.isArray(body?.detail) && body.detail[0]?.msg) {
      return new ApiError(String(body.detail[0].msg), response.status, 'VALIDATION_ERROR')
    }
  } catch {
    // ignore non-JSON body
  }
  return new ApiError(`Request failed (${response.status} ${response.statusText})`, response.status)
}

async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null,
): Promise<T> {
  const headers = new Headers(options.headers)
  if (options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  })

  if (!response.ok) {
    const err = await parseErrorResponse(response)
    if (response.status === 401 && token && onUnauthorizedHandler) {
      onUnauthorizedHandler()
    }
    throw err
  }

  return (await response.json()) as T
}

// --- Auth & Profile ---

export function registerUser(payload: {
  email: string
  password: string
  full_name: string
  diet: DietType
  allergens: string[]
  city: string
  budget: number | null
  address?: string
}): Promise<AuthResponse> {
  return apiFetch<AuthResponse>('/api/auth/register', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function loginUser(payload: { email: string; password: string }): Promise<AuthResponse> {
  return apiFetch<AuthResponse>('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchMe(token: string): Promise<UserProfile> {
  return apiFetch<UserProfile>('/api/auth/me', {}, token)
}

export function updateMe(
  token: string,
  payload: {
    full_name?: string
    diet?: DietType
    allergens?: string[]
    city?: string
    budget?: number
    clear_budget?: boolean
    address?: string
  },
): Promise<UserProfile> {
  return apiFetch<UserProfile>(
    '/api/auth/me',
    {
      method: 'PATCH',
      body: JSON.stringify(payload),
    },
    token,
  )
}

// --- Cart ---

export function fetchCart(token: string): Promise<Cart> {
  return apiFetch<Cart>('/api/cart', {}, token)
}

export function addCartItem(
  token: string,
  dish_id: string,
  quantity = 1,
  replace_cart = false,
): Promise<Cart> {
  return apiFetch<Cart>(
    '/api/cart/items',
    {
      method: 'POST',
      body: JSON.stringify({ dish_id, quantity, replace_cart }),
    },
    token,
  )
}

export function updateCartItemQty(
  token: string,
  dish_id: string,
  quantity: number,
): Promise<Cart> {
  return apiFetch<Cart>(
    `/api/cart/items/${encodeURIComponent(dish_id)}`,
    {
      method: 'PATCH',
      body: JSON.stringify({ quantity }),
    },
    token,
  )
}

export function removeCartItem(token: string, dish_id: string): Promise<Cart> {
  return apiFetch<Cart>(
    `/api/cart/items/${encodeURIComponent(dish_id)}`,
    { method: 'DELETE' },
    token,
  )
}

export function clearCart(token: string): Promise<Cart> {
  return apiFetch<Cart>('/api/cart', { method: 'DELETE' }, token)
}

// --- Orders ---

export async function fetchOrders(token: string): Promise<Order[]> {
  const res = await apiFetch<{ count: number; orders: Order[] }>('/api/orders', {}, token)
  return res.orders
}

export function fetchOrder(token: string, orderId: string): Promise<Order> {
  return apiFetch<Order>(`/api/orders/${encodeURIComponent(orderId)}`, {}, token)
}

export function cancelOrder(token: string, orderId: string, reason?: string): Promise<Order> {
  return apiFetch<Order>(
    `/api/orders/${encodeURIComponent(orderId)}/cancel`,
    {
      method: 'POST',
      body: JSON.stringify({ reason: reason ?? 'Cancelled by user in Twiggy Genie' }),
    },
    token,
  )
}

// --- Chat Sessions ---

export async function fetchChatSessions(token: string): Promise<ChatSessionSummary[]> {
  const res = await apiFetch<{ count: number; sessions: ChatSessionSummary[] }>(
    '/api/chat/sessions',
    {},
    token,
  )
  return res.sessions
}

export function fetchChatSession(token: string, sessionId: string): Promise<ChatSessionDetail> {
  return apiFetch<ChatSessionDetail>(
    `/api/chat/sessions/${encodeURIComponent(sessionId)}`,
    {},
    token,
  )
}

// --- SSE Streaming Chat ---

export type StreamCallbacks = {
  onSession?: (data: {
    session_id: string
    pending_confirmation_id: string | null
    requires_extra_confirmation: boolean
    extra_confirmation_granted: boolean
    effective_budget?: number | null
  }) => void
  onToolCall?: (data: { tool: string; arguments: Record<string, unknown> }) => void
  onToolResult?: (data: {
    tool: string
    arguments: Record<string, unknown>
    result: Record<string, unknown>
  }) => void
  onPreview?: (data: OrderPreview) => void
  onOrder?: (data: Order) => void
  onMessage?: (data: {
    session_id: string
    message_id: string
    reply: string
    preview: OrderPreview | null
    order: Order | null
    pending_confirmation_id: string | null
    requires_extra_confirmation: boolean
    extra_confirmation_granted: boolean
    effective_budget?: number | null
  }) => void
  onDone?: (data: { session_id: string }) => void
  onError?: (data: { code?: string; message: string }) => void
}

export async function streamChat(
  token: string,
  payload: { message: string; session_id?: string | null },
  callbacks: StreamCallbacks,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
    signal,
  })

  if (!response.ok) {
    const err = await parseErrorResponse(response)
    if (response.status === 401 && onUnauthorizedHandler) {
      onUnauthorizedHandler()
    }
    throw err
  }

  if (!response.body) {
    throw new ApiError('Streaming response body unavailable.', 500)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  const dispatchBlock = (block: string) => {
    const lines = block.split(/\r?\n/)
    let eventName = 'message'
    const dataLines: string[] = []
    for (const line of lines) {
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim()
      } else if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trim())
      }
    }
    if (dataLines.length === 0) return
    const rawData = dataLines.join('\n')
    let parsed: unknown
    try {
      parsed = JSON.parse(rawData)
    } catch {
      return
    }

    switch (eventName) {
      case 'session':
        callbacks.onSession?.(parsed as Parameters<NonNullable<StreamCallbacks['onSession']>>[0])
        break
      case 'tool_call':
        callbacks.onToolCall?.(parsed as Parameters<NonNullable<StreamCallbacks['onToolCall']>>[0])
        break
      case 'tool_result':
        callbacks.onToolResult?.(
          parsed as Parameters<NonNullable<StreamCallbacks['onToolResult']>>[0],
        )
        break
      case 'preview':
        callbacks.onPreview?.(parsed as OrderPreview)
        break
      case 'order':
        callbacks.onOrder?.(parsed as Order)
        break
      case 'message':
        callbacks.onMessage?.(parsed as Parameters<NonNullable<StreamCallbacks['onMessage']>>[0])
        break
      case 'done':
        callbacks.onDone?.(parsed as { session_id: string })
        break
      case 'error':
        callbacks.onError?.(parsed as { code?: string; message: string })
        break
    }
  }

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const parts = buffer.split(/\r?\n\r?\n/)
    buffer = parts.pop() ?? ''
    for (const part of parts) {
      if (part.trim()) dispatchBlock(part)
    }
  }
  if (buffer.trim()) {
    dispatchBlock(buffer)
  }
}
