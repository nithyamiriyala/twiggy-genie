import type { Cart, UserProfile } from '../types/api'

type CartSidebarProps = {
  cart: Cart | null
  user: UserProfile
  effectiveBudget?: number | null
  busyDishId: string | null
  onUpdateQty: (dishId: string, quantity: number) => void
  onRemoveItem: (dishId: string) => void
  onClearCart: () => void
  onRequestPreview: () => void
  chatBusy: boolean
}

export function CartSidebar({
  cart,
  user,
  effectiveBudget,
  busyDishId,
  onUpdateQty,
  onRemoveItem,
  onClearCart,
  onRequestPreview,
  chatBusy,
}: CartSidebarProps) {
  const items = cart?.items ?? []
  const total = cart?.total_amount ?? 0
  const activeBudget = effectiveBudget ?? user.budget
  const withinActiveBudget = activeBudget === null || total <= activeBudget
  const budgetPct =
    activeBudget && activeBudget > 0 ? Math.min(100, Math.round((total / activeBudget) * 100)) : null

  return (
    <div className="flex flex-col h-full bg-white">
      {/* Header */}
      <div className="px-5 py-4 border-b border-stone-200/80 flex items-center justify-between">
        <div>
          <h2 className="text-base font-bold text-[#1C1917]">Your Cart</h2>
          <p className="text-xs text-stone-500">
            {cart?.restaurant_name ? (
              <>
                From <span className="font-semibold text-stone-700">{cart.restaurant_name}</span>
              </>
            ) : (
              'Empty basket'
            )}
          </p>
        </div>
        {items.length > 0 && (
          <button
            type="button"
            onClick={onClearCart}
            disabled={busyDishId !== null}
            className="text-xs font-semibold text-rose-600 hover:text-rose-700 disabled:opacity-50 cursor-pointer"
          >
            Clear
          </button>
        )}
      </div>

      {/* Safety Profile Indicators */}
      <div className="px-5 py-3 bg-[#FFFBF5] border-b border-stone-200/60 space-y-2">
        <div className="flex flex-wrap gap-1.5">
          <span className="inline-flex items-center rounded-full bg-orange-100 text-orange-800 px-2.5 py-0.5 text-[11px] font-semibold uppercase">
            {user.diet}
          </span>
          <span className="inline-flex items-center rounded-full bg-stone-100 text-stone-700 px-2.5 py-0.5 text-[11px] font-medium">
            {user.city}
          </span>
          {user.allergens.map((a) => (
            <span
              key={a}
              className="inline-flex items-center rounded-full bg-rose-50 text-rose-700 border border-rose-200 px-2 py-0.5 text-[11px] font-medium"
            >
              no {a.replace('_', ' ')}
            </span>
          ))}
        </div>

        {activeBudget !== null && (
          <div>
            <div className="flex items-center justify-between text-[11px] font-medium text-stone-600">
              <span>
                {effectiveBudget !== null && effectiveBudget !== undefined && effectiveBudget !== user.budget
                  ? `Request Budget: ₹${activeBudget}`
                  : `Budget: ₹${activeBudget}`}
              </span>
              <span className={!withinActiveBudget ? 'text-rose-600 font-bold' : ''}>
                ₹{total} used ({budgetPct ?? 0}%)
              </span>
            </div>
            <div className="mt-1 h-1.5 w-full rounded-full bg-stone-200 overflow-hidden">
              <div
                className={`h-full rounded-full transition-all ${
                  !withinActiveBudget ? 'bg-rose-500' : 'bg-[#F97316]'
                }`}
                style={{ width: `${budgetPct ?? 0}%` }}
              />
            </div>
          </div>
        )}
      </div>

      {/* Items List */}
      <div className="flex-1 overflow-y-auto px-5 py-4 space-y-3">
        {items.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center py-10">
            <div className="h-12 w-12 rounded-2xl bg-orange-50 text-[#F97316] flex items-center justify-center mb-3 text-xl">
              🍽️
            </div>
            <p className="text-sm font-semibold text-stone-700">Your cart is empty</p>
            <p className="mt-1 text-xs text-stone-500 max-w-[200px]">
              Ask Genie to find dishes matching your diet and budget, and they will appear here.
            </p>
          </div>
        ) : (
          items.map((item) => {
            const busy = busyDishId === item.dish_id
            return (
              <div
                key={item.dish_id}
                className="rounded-2xl border border-stone-200/80 bg-stone-50/50 p-3.5 animate-fade-slide"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`inline-block h-2.5 w-2.5 rounded-sm border ${
                          item.veg_type === 'veg'
                            ? 'border-emerald-600 bg-emerald-500'
                            : item.veg_type === 'egg'
                              ? 'border-amber-600 bg-amber-500'
                              : 'border-rose-600 bg-rose-500'
                        }`}
                        title={item.veg_type}
                      />
                      <p className="text-sm font-semibold text-[#1C1917] truncate">
                        {item.dish_name}
                      </p>
                    </div>
                    <p className="mt-0.5 text-xs text-stone-500">
                      ₹{item.unit_price} each · {item.prep_minutes}m prep
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => onRemoveItem(item.dish_id)}
                    disabled={busy}
                    className="text-xs text-stone-400 hover:text-rose-600 cursor-pointer"
                    aria-label={`Remove ${item.dish_name}`}
                  >
                    ✕
                  </button>
                </div>

                <div className="mt-3 flex items-center justify-between">
                  <div className="inline-flex items-center rounded-xl border border-stone-200 bg-white">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => onUpdateQty(item.dish_id, item.quantity - 1)}
                      className="px-2.5 py-1 text-sm font-bold text-stone-600 hover:text-[#F97316] disabled:opacity-40 cursor-pointer"
                    >
                      −
                    </button>
                    <span className="px-2.5 text-xs font-bold text-[#1C1917]">
                      {item.quantity}
                    </span>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => onUpdateQty(item.dish_id, item.quantity + 1)}
                      className="px-2.5 py-1 text-sm font-bold text-stone-600 hover:text-[#F97316] disabled:opacity-40 cursor-pointer"
                    >
                      +
                    </button>
                  </div>
                  <span className="text-sm font-bold text-[#1C1917]">₹{item.line_total}</span>
                </div>
              </div>
            )
          })
        )}
      </div>

      {/* Footer Totals */}
      {items.length > 0 && cart && (
        <div className="border-t border-stone-200/80 p-5 bg-[#FFFBF5] space-y-3">
          {cart.eta_minutes !== null && (
            <div className="flex items-center justify-between rounded-xl bg-orange-50 border border-orange-200/70 px-3 py-2 text-xs">
              <span className="font-medium text-orange-900">Estimated Delivery</span>
              <span className="font-bold text-orange-700">
                ~{cart.eta_minutes} mins ({cart.distance_km} km)
              </span>
            </div>
          )}

          {cart.requires_extra_confirmation && (
            <div className="rounded-xl bg-amber-50 border border-amber-200 px-3 py-2 text-[11px] font-medium text-amber-900">
              High-value order (&gt; ₹2,000): Genie will require a second explicit confirmation.
            </div>
          )}

          <dl className="space-y-1.5 text-xs">
            <div className="flex justify-between text-stone-600">
              <dt>Subtotal ({cart.item_count} items)</dt>
              <dd>₹{cart.subtotal}</dd>
            </div>
            <div className="flex justify-between text-stone-600">
              <dt>Delivery Fee</dt>
              <dd>{cart.delivery_fee === 0 ? 'FREE' : `₹${cart.delivery_fee}`}</dd>
            </div>
            <div className="flex justify-between text-stone-600">
              <dt>Taxes</dt>
              <dd>₹{cart.tax}</dd>
            </div>
            <div className="flex justify-between text-sm font-extrabold text-[#1C1917] pt-1.5 border-t border-stone-200">
              <dt>Total</dt>
              <dd>₹{cart.total_amount}</dd>
            </div>
          </dl>

          <button
            type="button"
            disabled={chatBusy}
            onClick={onRequestPreview}
            className="w-full rounded-xl bg-[#F97316] hover:bg-[#EA580C] disabled:opacity-50 text-white font-semibold py-2.5 text-sm shadow-md shadow-orange-500/20 transition-all cursor-pointer"
          >
            Preview & Checkout with Genie
          </button>
        </div>
      )}
    </div>
  )
}
