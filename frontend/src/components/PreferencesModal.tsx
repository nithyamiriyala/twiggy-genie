import { useState, type FormEvent } from 'react'
import { ApiError, updateMe } from '../lib/api'
import {
  SUPPORTED_ALLERGENS,
  SUPPORTED_CITIES,
  type DietType,
  type UserProfile,
} from '../types/api'

type PreferencesModalProps = {
  user: UserProfile
  token: string
  onSaved: (updated: UserProfile) => void
  onClose: () => void
}

const DIETS: DietType[] = ['veg', 'jain', 'eggetarian', 'nonveg']

export function PreferencesModal({ user, token, onSaved, onClose }: PreferencesModalProps) {
  const [fullName, setFullName] = useState(user.full_name)
  const [city, setCity] = useState(user.city)
  const [address, setAddress] = useState(user.address)
  const [diet, setDiet] = useState<DietType>(user.diet)
  const [allergens, setAllergens] = useState<string[]>(user.allergens)
  const [budgetInput, setBudgetInput] = useState(user.budget !== null ? String(user.budget) : '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  function toggleAllergen(item: string) {
    setAllergens((prev) =>
      prev.includes(item) ? prev.filter((a) => a !== item) : [...prev, item],
    )
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    const trimmedBudget = budgetInput.trim()
    const parsedBudget = trimmedBudget ? Number(trimmedBudget) : null
    if (parsedBudget !== null && (!Number.isInteger(parsedBudget) || parsedBudget <= 0)) {
      setError('Budget must be a positive whole number in INR.')
      return
    }

    setSaving(true)
    try {
      const updated = await updateMe(token, {
        full_name: fullName.trim() || user.full_name,
        city,
        address: address.trim() || `${city} City Center`,
        diet,
        allergens,
        ...(parsedBudget !== null ? { budget: parsedBudget } : { clear_budget: true }),
      })
      onSaved(updated)
      onClose()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to update preferences.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 bg-black/45 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="w-full max-w-lg rounded-3xl bg-white border border-stone-200 shadow-2xl p-6 max-h-[90vh] overflow-y-auto animate-fade-slide">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-xl font-bold text-[#1C1917]">Food & Delivery Preferences</h2>
            <p className="text-xs text-stone-500 mt-0.5">
              Updating preferences invalidates any pending unplaced order previews.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="h-8 w-8 rounded-full bg-stone-100 hover:bg-stone-200 text-stone-600 flex items-center justify-center cursor-pointer"
          >
            ✕
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-sm text-rose-700">
            {error}
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} className="mt-5 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600 mb-1">
                Name
              </label>
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm focus:border-[#F97316] focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600 mb-1">
                City
              </label>
              <select
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm focus:border-[#F97316] focus:outline-none"
              >
                {SUPPORTED_CITIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600 mb-1">
              Delivery Address
            </label>
            <input
              type="text"
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm focus:border-[#F97316] focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600 mb-1.5">
              Diet
            </label>
            <div className="grid grid-cols-4 gap-2">
              {DIETS.map((d) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => setDiet(d)}
                  className={`rounded-xl border py-2 text-xs font-semibold uppercase cursor-pointer ${
                    diet === d
                      ? 'border-[#F97316] bg-orange-50 text-[#EA580C]'
                      : 'border-stone-200 text-stone-600 hover:bg-stone-50'
                  }`}
                >
                  {d}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600 mb-1.5">
              Allergens to Exclude
            </label>
            <div className="flex flex-wrap gap-2">
              {SUPPORTED_ALLERGENS.map((a) => {
                const active = allergens.includes(a)
                return (
                  <button
                    key={a}
                    type="button"
                    onClick={() => toggleAllergen(a)}
                    className={`rounded-full px-3 py-1 text-xs font-semibold cursor-pointer ${
                      active ? 'bg-[#1C1917] text-white' : 'bg-stone-100 text-stone-600'
                    }`}
                  >
                    {a.replace('_', ' ')}
                  </button>
                )
              })}
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600 mb-1">
              Default Budget (INR, leave blank for no limit)
            </label>
            <input
              type="number"
              min={1}
              value={budgetInput}
              onChange={(e) => setBudgetInput(e.target.value)}
              placeholder="No budget limit"
              className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm focus:border-[#F97316] focus:outline-none"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-stone-200 px-4 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-50 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-xl bg-[#F97316] hover:bg-[#EA580C] disabled:opacity-50 px-5 py-2 text-sm font-semibold text-white cursor-pointer"
            >
              {saving ? 'Saving…' : 'Save Preferences'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
