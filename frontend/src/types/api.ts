export type DietType = 'veg' | 'jain' | 'eggetarian' | 'nonveg'

export type OrderStatus =
  | 'PLACED'
  | 'ACCEPTED'
  | 'PREPARING'
  | 'OUT_FOR_DELIVERY'
  | 'DELIVERED'
  | 'CANCELLED'

export type UserProfile = {
  id: string
  email: string
  full_name: string
  diet: DietType
  allergens: string[]
  city: string
  budget: number | null
  address: string
  lat: number
  lng: number
  is_eval_user: boolean
}

export type AuthResponse = {
  token: string
  access_token: string
  token_type: string
  expires_at: string
  user: UserProfile
}

export type CartItem = {
  dish_id: string
  dish_name: string
  veg_type: 'veg' | 'egg' | 'nonveg'
  jain_friendly: boolean
  allergens: string[]
  quantity: number
  unit_price: number
  prep_minutes: number
  line_total: number
}

export type Cart = {
  cart_id: string
  user_id: string
  version: number
  restaurant_id: string | null
  restaurant_name: string | null
  restaurant_is_open: boolean | null
  items: CartItem[]
  item_count: number
  subtotal: number
  delivery_fee: number
  tax: number
  total_amount: number
  budget: number | null
  within_budget: boolean
  requires_extra_confirmation: boolean
  distance_km: number | null
  eta_minutes: number | null
  updated_at: string | null
}

export type OrderPreviewItem = {
  dish_id: string
  dish_name: string
  quantity: number
  unit_price: number
  line_total: number
}

export type OrderPreview = {
  confirmation_id: string
  expires_at: string
  cart_version: number
  restaurant_id: string
  restaurant_name: string
  items: OrderPreviewItem[]
  delivery_address: string
  delivery_lat: number
  delivery_lng: number
  subtotal: number
  delivery_fee: number
  tax: number
  total_amount: number
  distance_km: number
  eta_minutes: number
  requires_extra_confirmation: boolean
  extra_confirmed: boolean
  message: string
}

export type OrderEvent = {
  status: OrderStatus
  note: string
  created_at: string
}

export type Order = {
  id: string
  user_id: string
  restaurant_id: string
  restaurant_name: string | null
  confirmation_id: string
  status: OrderStatus
  subtotal: number
  delivery_fee: number
  tax: number
  total_amount: number
  delivery_address: string
  delivery_lat: number
  delivery_lng: number
  distance_km: number
  eta_minutes: number
  cancellation_reason: string | null
  items: OrderPreviewItem[]
  events: OrderEvent[]
  created_at: string
  updated_at: string
}

export type ToolEvent = {
  tool: string
  arguments: Record<string, unknown>
  result?: Record<string, unknown>
  status: 'running' | 'ok' | 'error'
}

export type ChatSessionSummary = {
  id: string
  title: string
  pending_confirmation_id: string | null
  requires_extra_confirmation: boolean
  created_at: string
  updated_at: string
}

export type ChatMessageRecord = {
  id: string
  role: 'user' | 'assistant'
  content: string
  tool_events: Array<{
    tool: string
    arguments: Record<string, unknown>
    result?: Record<string, unknown>
  }>
  preview_data: OrderPreview | null
  order_data: Order | null
  token_usage: { model?: string; prompt_tokens?: number; candidate_tokens?: number } | null
  created_at: string
}

export type ChatSessionDetail = {
  id: string
  title: string
  pending_confirmation_id: string | null
  requires_extra_confirmation: boolean
  extra_confirmation_granted: boolean
  messages: ChatMessageRecord[]
}

export type UiChatMessage = {
  id: string
  role: 'user' | 'assistant'
  content: string
  toolEvents: ToolEvent[]
  preview: OrderPreview | null
  order: Order | null
  streaming?: boolean
  error?: string | null
  createdAt?: string
}

export const SUPPORTED_CITIES = [
  'Bengaluru',
  'Mumbai',
  'Delhi',
  'Hyderabad',
  'Chennai',
  'Pune',
] as const

export const SUPPORTED_ALLERGENS = [
  'peanut',
  'tree_nut',
  'dairy',
  'gluten',
  'soy',
  'egg',
  'shellfish',
] as const
