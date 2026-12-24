import { useEffect, useState } from 'react'
import { ApiError, cancelOrder, fetchOrders } from '../lib/api'
import type { Order, OrderStatus } from '../types/api'

type OrdersViewProps = {
  token: string
  onBackToChat: () => void
}

const STEPS: Array<{ status: OrderStatus; label: string }> = [
  { status: 'PLACED', label: 'Placed' },
  { status: 'ACCEPTED', label: 'Accepted' },
  { status: 'PREPARING', label: 'Preparing' },
  { status: 'OUT_FOR_DELIVERY', label: 'Out for Delivery' },
  { status: 'DELIVERED', label: 'Delivered' },
]

const CANCELLABLE: OrderStatus[] = ['PLACED', 'ACCEPTED', 'PREPARING']

export function OrdersView({ token, onBackToChat }: OrdersViewProps) {
  const [orders, setOrders] = useState<Order[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [cancellingId, setCancellingId] = useState<string | null>(null)

  async function loadOrders(silent = false) {
    if (!silent) setLoading(true)
    try {
      const data = await fetchOrders(token)
      setOrders(data)
      setError(null)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load orders.')
    } finally {
      if (!silent) setLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    fetchOrders(token)
      .then((data) => {
        if (active) {
          setOrders(data)
          setError(null)
        }
      })
      .catch((err) => {
        if (active) setError(err instanceof ApiError ? err.message : 'Unable to load orders.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    // Bounded polling every 5s while any order is still active
    const interval = setInterval(() => {
      fetchOrders(token)
        .then((data) => {
          if (active) {
            setOrders(data)
            setError(null)
          }
        })
        .catch(() => {})
    }, 5000)
    return () => {
      active = false
      clearInterval(interval)
    }
  }, [token])

  async function handleCancel(orderId: string) {
    setCancellingId(orderId)
    setError(null)
    try {
      const updated = await cancelOrder(token, orderId)
      setOrders((prev) => prev.map((o) => (o.id === orderId ? updated : o)))
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not cancel order.')
    } finally {
      setCancellingId(null)
    }
  }

  return (
    <div className="flex-1 overflow-y-auto p-6 max-w-4xl mx-auto w-full space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-2xl font-bold text-[#1C1917]">My Orders</h2>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-100 text-amber-800 px-2.5 py-0.5 text-[11px] font-semibold">
              <span className="h-1.5 w-1.5 rounded-full bg-amber-500 animate-pulse" />
              Simulated Live Tracking
            </span>
          </div>
          <p className="text-sm text-stone-500 mt-0.5">
            Status updates automatically every ~5s based on simulated kitchen & delivery milestones.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void loadOrders(false)}
            className="rounded-xl border border-stone-200 bg-white px-3.5 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50 cursor-pointer"
          >
            Refresh
          </button>
          <button
            type="button"
            onClick={onBackToChat}
            className="rounded-xl bg-[#F97316] hover:bg-[#EA580C] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
          >
            Back to Genie
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="space-y-4">
          {[1, 2].map((n) => (
            <div key={n} className="h-40 rounded-2xl bg-white border border-stone-200 animate-pulse" />
          ))}
        </div>
      ) : orders.length === 0 ? (
        <div className="rounded-3xl bg-white border border-stone-200 p-10 text-center">
          <p className="text-lg font-bold text-[#1C1917]">No orders yet</p>
          <p className="mt-1 text-sm text-stone-500">
            Start a conversation with Twiggy Genie to discover restaurants and place your first order.
          </p>
        </div>
      ) : (
        <div className="space-y-5">
          {orders.map((order) => {
            const isCancelled = order.status === 'CANCELLED'
            const stepIndex = STEPS.findIndex((s) => s.status === order.status)
            const canCancel = CANCELLABLE.includes(order.status)

            return (
              <div
                key={order.id}
                className="rounded-3xl bg-white border border-stone-200/80 shadow-sm p-5 sm:p-6 space-y-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-lg font-bold text-[#1C1917]">
                        {order.restaurant_name ?? order.restaurant_id}
                      </h3>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase ${
                          isCancelled
                            ? 'bg-rose-100 text-rose-700'
                            : order.status === 'DELIVERED'
                              ? 'bg-emerald-100 text-emerald-700'
                              : 'bg-orange-100 text-orange-700'
                        }`}
                      >
                        {order.status.replace(/_/g, ' ')}
                      </span>
                    </div>
                    <p className="text-xs text-stone-500 mt-0.5 font-mono">
                      {order.id} · ETA ~{order.eta_minutes} mins · {order.delivery_address}
                    </p>
                  </div>

                  <div className="text-right">
                    <div className="text-lg font-extrabold text-[#1C1917]">
                      ₹{order.total_amount}
                    </div>
                    {canCancel && (
                      <button
                        type="button"
                        disabled={cancellingId === order.id}
                        onClick={() => void handleCancel(order.id)}
                        className="mt-1 rounded-lg border border-rose-200 bg-rose-50 hover:bg-rose-100 px-3 py-1 text-xs font-semibold text-rose-700 disabled:opacity-50 cursor-pointer"
                      >
                        {cancellingId === order.id ? 'Cancelling…' : 'Cancel Order'}
                      </button>
                    )}
                  </div>
                </div>

                {/* 5-step Lifecycle Stepper */}
                {!isCancelled ? (
                  <div className="grid grid-cols-5 gap-2 pt-2">
                    {STEPS.map((step, idx) => {
                      const reached = stepIndex >= idx
                      return (
                        <div key={step.status} className="space-y-1.5">
                          <div
                            className={`h-2 rounded-full transition-all ${
                              reached ? 'bg-[#F97316]' : 'bg-stone-200'
                            }`}
                          />
                          <p
                            className={`text-[11px] font-semibold text-center ${
                              reached ? 'text-[#1C1917]' : 'text-stone-400'
                            }`}
                          >
                            {step.label}
                          </p>
                        </div>
                      )
                    })}
                  </div>
                ) : (
                  <div className="rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2 text-xs text-rose-700">
                    Cancelled: {order.cancellation_reason ?? 'Cancelled by user.'}
                  </div>
                )}

                {/* Items & Event Timeline */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2 border-t border-stone-100 text-xs">
                  <div>
                    <p className="font-semibold text-stone-500 uppercase tracking-wider mb-1.5">
                      Items
                    </p>
                    <ul className="space-y-1 text-stone-700">
                      {order.items.map((it) => (
                        <li key={it.dish_id} className="flex justify-between">
                          <span>
                            {it.quantity}× {it.dish_name}
                          </span>
                          <span className="font-semibold">₹{it.line_total}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <p className="font-semibold text-stone-500 uppercase tracking-wider mb-1.5">
                      Simulated Timeline
                    </p>
                    <ul className="space-y-1 text-stone-600">
                      {order.events.map((ev, i) => (
                        <li key={`${ev.status}-${i}`} className="flex justify-between gap-2">
                          <span className="font-medium text-stone-800">{ev.status}</span>
                          <span className="truncate text-stone-500">{ev.note}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
