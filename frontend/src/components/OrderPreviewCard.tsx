import type { OrderPreview } from '../types/api'

type OrderPreviewCardProps = {
  preview: OrderPreview
  isActive: boolean
  isHighValueFirstApproved: boolean
  disabled: boolean
  onConfirm: () => void
  onCancelPreview: () => void
}

export function OrderPreviewCard({
  preview,
  isActive,
  isHighValueFirstApproved,
  disabled,
  onConfirm,
  onCancelPreview,
}: OrderPreviewCardProps) {
  const expiresLabel = (() => {
    try {
      return new Date(preview.expires_at).toLocaleTimeString([], {
        hour: '2-digit',
        minute: '2-digit',
      })
    } catch {
      return preview.expires_at
    }
  })()

  return (
    <div
      className={`my-2 rounded-3xl border p-4 sm:p-5 shadow-sm transition-all ${
        isActive
          ? 'border-orange-300 bg-gradient-to-br from-white to-orange-50/50'
          : 'border-stone-200 bg-stone-50 opacity-75'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <span className="text-[11px] font-bold uppercase tracking-wider text-[#F97316]">
            {isActive ? 'Order Preview — Awaiting Your Approval' : 'Previous Preview (Superseded / Completed)'}
          </span>
          <h4 className="text-base font-bold text-[#1C1917] mt-0.5">{preview.restaurant_name}</h4>
        </div>
        <span className="font-mono text-[11px] text-stone-500 bg-white border border-stone-200 rounded-lg px-2 py-1">
          Expires {expiresLabel}
        </span>
      </div>

      <ul className="mt-3 space-y-1.5 text-xs border-y border-stone-200/70 py-3">
        {preview.items.map((item) => (
          <li key={item.dish_id} className="flex justify-between text-stone-700">
            <span>
              {item.quantity}× {item.dish_name}
            </span>
            <span className="font-semibold">₹{item.line_total}</span>
          </li>
        ))}
      </ul>

      <div className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs text-stone-600">
        <div>
          <span className="font-semibold text-stone-800">Deliver to: </span>
          {preview.delivery_address}
        </div>
        <div className="sm:text-right">
          <span className="font-semibold text-stone-800">ETA: </span>~{preview.eta_minutes} mins (
          {preview.distance_km} km)
        </div>
      </div>

      {preview.requires_extra_confirmation && (
        <div className="mt-3 rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
          <span className="font-bold">High-Value Order (&gt; ₹2,000): </span>
          {isHighValueFirstApproved
            ? 'First confirmation received. Click below to send your final second approval.'
            : 'Two separate explicit confirmations are required before placing this order.'}
        </div>
      )}

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="text-xs text-stone-500">Total Payable</span>
          <div className="text-xl font-extrabold text-[#1C1917]">₹{preview.total_amount}</div>
        </div>

        {isActive && (
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={disabled}
              onClick={onCancelPreview}
              className="rounded-xl border border-stone-200 bg-white hover:bg-stone-100 disabled:opacity-50 px-3.5 py-2 text-xs font-semibold text-stone-700 cursor-pointer"
            >
              Edit Cart
            </button>
            <button
              type="button"
              disabled={disabled}
              onClick={onConfirm}
              className="rounded-xl bg-[#F97316] hover:bg-[#EA580C] disabled:opacity-50 px-5 py-2 text-xs font-bold text-white shadow-md shadow-orange-500/20 cursor-pointer"
            >
              {preview.requires_extra_confirmation && isHighValueFirstApproved
                ? 'Final Confirm (> ₹2,000)'
                : 'Confirm Order'}
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
