import { useState, type FormEvent } from 'react'
import { ApiError, loginUser, registerUser } from '../lib/api'
import {
  SUPPORTED_ALLERGENS,
  SUPPORTED_CITIES,
  type AuthResponse,
  type DietType,
} from '../types/api'

type AuthViewProps = {
  onAuthenticated: (auth: AuthResponse) => void
  sessionExpiredMessage?: string | null
}

const DIET_OPTIONS: Array<{ value: DietType; label: string; desc: string }> = [
  { value: 'veg', label: 'Vegetarian', desc: 'Plant-based & dairy' },
  { value: 'jain', label: 'Jain', desc: 'Strict Jain-friendly' },
  { value: 'eggetarian', label: 'Eggetarian', desc: 'Veg + egg dishes' },
  { value: 'nonveg', label: 'Non-Veg', desc: 'All dishes allowed' },
]

export function AuthView({ onAuthenticated, sessionExpiredMessage }: AuthViewProps) {
  const [mode, setMode] = useState<'login' | 'signup'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [city, setCity] = useState<string>('Bengaluru')
  const [address, setAddress] = useState('')
  const [diet, setDiet] = useState<DietType>('veg')
  const [allergens, setAllergens] = useState<string[]>([])
  const [budgetInput, setBudgetInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(sessionExpiredMessage ?? null)

  function toggleAllergen(item: string) {
    setAllergens((prev) =>
      prev.includes(item) ? prev.filter((a) => a !== item) : [...prev, item],
    )
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setError(null)

    if (!email.trim() || !email.includes('@')) {
      setError('Please enter a valid email address.')
      return
    }
    if (mode === 'signup' && password.length < 8) {
      setError('Password must be at least 8 characters.')
      return
    }
    if (!password) {
      setError('Please enter your password.')
      return
    }

    const parsedBudget = budgetInput.trim() ? Number(budgetInput.trim()) : null
    if (parsedBudget !== null && (!Number.isInteger(parsedBudget) || parsedBudget <= 0)) {
      setError('Default budget must be a positive whole number in INR.')
      return
    }

    setLoading(true)
    try {
      const auth =
        mode === 'login'
          ? await loginUser({ email: email.trim(), password })
          : await registerUser({
              email: email.trim(),
              password,
              full_name: fullName.trim() || 'Twiggy Foodie',
              city,
              address: address.trim() || `${city} City Center`,
              diet,
              allergens,
              budget: parsedBudget,
            })
      onAuthenticated(auth)
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message)
      } else {
        setError('Unable to reach Twiggy Genie backend. Please try again.')
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#FFFBF5] flex flex-col lg:flex-row">
      {/* Left Hero Panel */}
      <div className="lg:w-5/12 bg-gradient-to-br from-[#F97316] via-[#EA580C] to-[#1C1917] text-white p-8 lg:p-12 flex flex-col justify-between">
        <div>
          <div className="inline-flex items-center gap-2.5 rounded-full bg-white/15 backdrop-blur-sm px-3.5 py-1.5 text-xs font-semibold tracking-wide">
            <span className="h-2 w-2 rounded-full bg-amber-300" />
            AI-POWERED FOOD ORDERING
          </div>
          <h1 className="mt-6 text-4xl lg:text-5xl font-extrabold tracking-tight leading-tight">
            Twiggy Genie
          </h1>
          <p className="mt-3 text-lg text-orange-100 font-medium">
            Your cravings, one conversation away.
          </p>
        </div>

        <div className="my-8 space-y-4">
          <div className="rounded-2xl bg-white/10 backdrop-blur-sm border border-white/15 p-4">
            <p className="text-sm font-semibold text-amber-200">Diet & Allergy Guardrails</p>
            <p className="mt-1 text-sm text-orange-50/90">
              Every dish is checked against your Veg, Jain, Eggetarian, or Non-Veg profile and
              allergen exclusions before it ever enters your cart.
            </p>
          </div>
          <div className="rounded-2xl bg-white/10 backdrop-blur-sm border border-white/15 p-4">
            <p className="text-sm font-semibold text-amber-200">Transparent Checkout</p>
            <p className="mt-1 text-sm text-orange-50/90">
              Review live previews, delivery ETAs, and totals first—nothing is ordered without your
              explicit confirmation.
            </p>
          </div>
        </div>

        <p className="text-xs text-orange-200/80">
          Serving 120 kitchens & 3,000+ dishes across Bengaluru, Mumbai, Delhi, Hyderabad, Chennai,
          and Pune.
        </p>
      </div>

      {/* Right Auth Form */}
      <div className="flex-1 flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-lg rounded-3xl bg-white border border-stone-200/80 shadow-xl shadow-orange-950/5 p-6 sm:p-8">
          <div className="flex rounded-xl bg-stone-100 p-1">
            <button
              type="button"
              onClick={() => {
                setMode('login')
                setError(null)
              }}
              className={`flex-1 rounded-lg py-2 text-sm font-semibold transition-all cursor-pointer ${
                mode === 'login'
                  ? 'bg-white text-[#1C1917] shadow-sm'
                  : 'text-stone-500 hover:text-stone-800'
              }`}
            >
              Log In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('signup')
                setError(null)
              }}
              className={`flex-1 rounded-lg py-2 text-sm font-semibold transition-all cursor-pointer ${
                mode === 'signup'
                  ? 'bg-white text-[#1C1917] shadow-sm'
                  : 'text-stone-500 hover:text-stone-800'
              }`}
            >
              Create Account
            </button>
          </div>

          <h2 className="mt-6 text-2xl font-bold text-[#1C1917]">
            {mode === 'login' ? 'Welcome back' : 'Set up your food profile'}
          </h2>
          <p className="mt-1 text-sm text-stone-500">
            {mode === 'login'
              ? 'Sign in to continue ordering with Twiggy Genie.'
              : 'Tell Genie your preferences once so every recommendation stays safe.'}
          </p>

          {error && (
            <div
              role="alert"
              className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700"
            >
              {error}
            </div>
          )}

          <form onSubmit={(e) => void handleSubmit(e)} className="mt-5 space-y-4">
            {mode === 'signup' && (
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600 mb-1.5">
                  Full Name
                </label>
                <input
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Aarav Sharma"
                  required
                  className="w-full rounded-xl border border-stone-200 bg-stone-50/50 px-3.5 py-2.5 text-sm focus:border-[#F97316] focus:bg-white focus:outline-none focus:ring-2 focus:ring-orange-500/20"
                />
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600 mb-1.5">
                  Email
                </label>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  required
                  className="w-full rounded-xl border border-stone-200 bg-stone-50/50 px-3.5 py-2.5 text-sm focus:border-[#F97316] focus:bg-white focus:outline-none focus:ring-2 focus:ring-orange-500/20"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600 mb-1.5">
                  Password
                </label>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={mode === 'signup' ? 'Min 8 characters' : 'Your password'}
                  required
                  className="w-full rounded-xl border border-stone-200 bg-stone-50/50 px-3.5 py-2.5 text-sm focus:border-[#F97316] focus:bg-white focus:outline-none focus:ring-2 focus:ring-orange-500/20"
                />
              </div>
            </div>

            {mode === 'signup' && (
              <>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600 mb-1.5">
                      City
                    </label>
                    <select
                      value={city}
                      onChange={(e) => setCity(e.target.value)}
                      className="w-full rounded-xl border border-stone-200 bg-stone-50/50 px-3.5 py-2.5 text-sm focus:border-[#F97316] focus:bg-white focus:outline-none"
                    >
                      {SUPPORTED_CITIES.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600 mb-1.5">
                      Default Budget (INR, optional)
                    </label>
                    <input
                      type="number"
                      min={1}
                      value={budgetInput}
                      onChange={(e) => setBudgetInput(e.target.value)}
                      placeholder="e.g. 500"
                      className="w-full rounded-xl border border-stone-200 bg-stone-50/50 px-3.5 py-2.5 text-sm focus:border-[#F97316] focus:bg-white focus:outline-none"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600 mb-1.5">
                    Delivery Address
                  </label>
                  <input
                    type="text"
                    value={address}
                    onChange={(e) => setAddress(e.target.value)}
                    placeholder={`100 Feet Road, Indiranagar, ${city}`}
                    className="w-full rounded-xl border border-stone-200 bg-stone-50/50 px-3.5 py-2.5 text-sm focus:border-[#F97316] focus:bg-white focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600 mb-1.5">
                    Dietary Preference
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    {DIET_OPTIONS.map((opt) => (
                      <button
                        key={opt.value}
                        type="button"
                        onClick={() => setDiet(opt.value)}
                        className={`text-left rounded-xl border p-2.5 transition-all cursor-pointer ${
                          diet === opt.value
                            ? 'border-[#F97316] bg-orange-50 ring-1 ring-[#F97316]'
                            : 'border-stone-200 hover:border-stone-300'
                        }`}
                      >
                        <div className="text-sm font-semibold text-[#1C1917]">{opt.label}</div>
                        <div className="text-xs text-stone-500">{opt.desc}</div>
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600 mb-1.5">
                    Allergens to Avoid
                  </label>
                  <div className="flex flex-wrap gap-2">
                    {SUPPORTED_ALLERGENS.map((a) => {
                      const active = allergens.includes(a)
                      return (
                        <button
                          key={a}
                          type="button"
                          onClick={() => toggleAllergen(a)}
                          className={`rounded-full px-3 py-1 text-xs font-semibold transition-all cursor-pointer ${
                            active
                              ? 'bg-[#1C1917] text-white'
                              : 'bg-stone-100 text-stone-600 hover:bg-stone-200'
                          }`}
                        >
                          {a.replace('_', ' ')}
                        </button>
                      )
                    })}
                  </div>
                </div>
              </>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-[#F97316] hover:bg-[#EA580C] disabled:opacity-60 text-white font-semibold py-3 text-sm shadow-lg shadow-orange-500/25 transition-all cursor-pointer"
            >
              {loading
                ? 'Please wait…'
                : mode === 'login'
                  ? 'Log In to Twiggy Genie'
                  : 'Create Account & Start Ordering'}
            </button>
          </form>
        </div>
      </div>
    </div>
  )
}
