import { useState } from 'react'
import type { ToolEvent } from '../types/api'

type ToolTraceProps = {
  events: ToolEvent[]
  onQuickAddDish?: (dishId: string, dishName: string) => void
  onQuickBrowseMenu?: (restaurantId: string, restaurantName: string) => void
}

const TOOL_LABELS: Record<string, string> = {
  search_restaurants: 'Searching open restaurants',
  get_menu: 'Checking restaurant menu',
  add_to_cart: 'Adding item to cart',
  update_cart: 'Updating cart',
  view_cart: 'Checking your cart',
  preview_order: 'Preparing order preview',
  place_order: 'Placing confirmed order',
  track_order: 'Tracking order status',
  cancel_order: 'Cancelling order',
}

type RestaurantCardData = {
  id: string
  name: string
  city: string
  cuisine: string
  rating: number
  min_eta_minutes?: number
  distance_km?: number
  sample_safe_dishes?: DishCardData[]
}

type DishCardData = {
  id: string
  name: string
  veg_type: string
  jain_friendly: boolean
  spice_level: number
  allergens: string[]
  price: number
  eta_minutes?: number
  rating: number
}

export function ToolTrace({ events, onQuickAddDish, onQuickBrowseMenu }: ToolTraceProps) {
  const [expandedIdx, setExpandedIdx] = useState<number | null>(null)

  if (events.length === 0) return null

  // Collect structured restaurant & dish cards from MCP tool outputs
  const restaurants: RestaurantCardData[] = []
  const dishes: DishCardData[] = []

  for (const ev of events) {
    if (ev.status !== 'ok' || !ev.result) continue
    if (ev.tool === 'search_restaurants' && Array.isArray(ev.result.restaurants)) {
      for (const r of ev.result.restaurants as RestaurantCardData[]) {
        if (!restaurants.some((x) => x.id === r.id)) {
          restaurants.push(r)
        }
      }
    }
    if (ev.tool === 'get_menu' && Array.isArray(ev.result.dishes)) {
      for (const d of ev.result.dishes as DishCardData[]) {
        if (!dishes.some((x) => x.id === d.id)) {
          dishes.push(d)
        }
      }
    }
  }

  return (
    <div className="space-y-3 my-2">
      {/* Compact MCP Tool Activity Pills */}
      <div className="rounded-2xl border border-stone-200/80 bg-stone-50/80 p-3 space-y-2">
        <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-stone-500">
          <span>MCP Tool Activity ({events.length})</span>
          <span className="text-[10px] font-medium text-stone-400">Streamable HTTP /mcp</span>
        </div>
        <div className="space-y-1.5">
          {events.map((ev, idx) => {
            const label = TOOL_LABELS[ev.tool] ?? ev.tool
            const isOpen = expandedIdx === idx
            return (
              <div key={`${ev.tool}-${idx}`} className="rounded-xl bg-white border border-stone-200/70">
                <button
                  type="button"
                  onClick={() => setExpandedIdx(isOpen ? null : idx)}
                  className="w-full px-3 py-2 flex items-center justify-between gap-2 text-left text-xs cursor-pointer hover:bg-stone-50/70 rounded-xl"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span
                      className={`h-2 w-2 rounded-full shrink-0 ${
                        ev.status === 'running'
                          ? 'bg-amber-400 animate-pulse'
                          : ev.status === 'error'
                            ? 'bg-rose-500'
                            : 'bg-emerald-500'
                      }`}
                    />
                    <span className="font-semibold text-stone-800 truncate">{label}</span>
                    <span className="font-mono text-[10px] text-stone-400 hidden sm:inline">
                      {ev.tool}
                    </span>
                  </div>
                  <span className="text-[11px] font-medium text-stone-400 shrink-0">
                    {isOpen ? 'Hide' : 'Details'}
                  </span>
                </button>
                {isOpen && (
                  <div className="px-3 pb-3 pt-1 border-t border-stone-100 text-[11px] font-mono space-y-1.5 overflow-x-auto">
                    <div>
                      <span className="text-stone-400">args: </span>
                      <span className="text-stone-700">{JSON.stringify(ev.arguments)}</span>
                    </div>
                    {ev.result && (
                      <pre className="bg-stone-900 text-stone-100 rounded-lg p-2 max-h-44 overflow-auto text-[10px]">
                        {JSON.stringify(ev.result, null, 2)}
                      </pre>
                    )}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </div>

      {/* Inline Restaurant Cards */}
      {restaurants.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          {restaurants.slice(0, 4).map((r) => (
            <div
              key={r.id}
              className="rounded-2xl border border-stone-200 bg-white p-3.5 shadow-xs hover:border-orange-300 transition-colors"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h4 className="text-sm font-bold text-[#1C1917]">{r.name}</h4>
                  <p className="text-xs text-stone-500">
                    {r.cuisine} · {r.city}
                  </p>
                </div>
                <span className="rounded-lg bg-emerald-50 text-emerald-700 px-2 py-0.5 text-xs font-bold">
                  ★ {r.rating}
                </span>
              </div>
              <div className="mt-2 flex items-center justify-between text-xs text-stone-500">
                <span>
                  {r.min_eta_minutes ? `~${r.min_eta_minutes} mins` : ''}
                  {r.distance_km !== undefined ? ` · ${r.distance_km} km` : ''}
                </span>
                {onQuickBrowseMenu && (
                  <button
                    type="button"
                    onClick={() => onQuickBrowseMenu(r.id, r.name)}
                    className="font-semibold text-[#F97316] hover:text-[#EA580C] cursor-pointer"
                  >
                    View Menu →
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Inline Dish Cards */}
      {dishes.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          {dishes.slice(0, 6).map((d) => (
            <div
              key={d.id}
              className="rounded-2xl border border-stone-200 bg-white p-3.5 shadow-xs flex flex-col justify-between"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`inline-block h-2.5 w-2.5 rounded-sm border shrink-0 ${
                        d.veg_type === 'veg'
                          ? 'border-emerald-600 bg-emerald-500'
                          : d.veg_type === 'egg'
                            ? 'border-amber-600 bg-amber-500'
                            : 'border-rose-600 bg-rose-500'
                      }`}
                    />
                    <h4 className="text-sm font-bold text-[#1C1917] leading-snug">{d.name}</h4>
                  </div>
                  <span className="text-sm font-extrabold text-[#1C1917]">₹{d.price}</span>
                </div>
                <p className="mt-1 text-[11px] text-stone-500">
                  ★ {d.rating} · Spice {d.spice_level}/5
                  {d.eta_minutes ? ` · ~${d.eta_minutes}m` : ''}
                  {d.jain_friendly ? ' · Jain' : ''}
                </p>
              </div>
              {onQuickAddDish && (
                <button
                  type="button"
                  onClick={() => onQuickAddDish(d.id, d.name)}
                  className="mt-2.5 w-full rounded-xl bg-orange-50 hover:bg-orange-100 text-[#EA580C] font-semibold py-1.5 text-xs transition-colors cursor-pointer"
                >
                  + Add via Genie
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
