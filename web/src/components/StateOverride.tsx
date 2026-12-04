import { useEffect, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import type { LeadDetail, LeadRow } from '../types/api'
import { ALL_STATES, STATE_LABELS } from '../constants/states'

interface Props {
  email: string
  currentState: string
}

export default function StateOverride({ email, currentState }: Props) {
  const [selected, setSelected] = useState(currentState)
  const [confirming, setConfirming] = useState(false)
  const queryClient = useQueryClient()

  const mutation = useMutation({
    mutationFn: (state: string) => api.updateState(email, state),
    onSuccess: (updated: LeadRow) => {
      queryClient.setQueryData(['lead', email], (old: LeadDetail | undefined) =>
        old ? { ...old, ...updated } : old,
      )
      queryClient.invalidateQueries({ queryKey: ['leads'] })
      setConfirming(false)
    },
  })

  const isDirty = selected !== currentState

  useEffect(() => {
    if (!isDirty) setConfirming(false)
  }, [isDirty])

  const handleSave = () => {
    if (!confirming) {
      setConfirming(true)
      return
    }
    mutation.mutate(selected)
  }

  return (
    <div className="flex items-center gap-3 flex-wrap">
      <select
        value={selected}
        onChange={(e) => {
          setSelected(e.target.value)
          setConfirming(false)
        }}
        className="border border-gray-300 rounded px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
      >
        {ALL_STATES.map((s) => (
          <option key={s} value={s}>
            {STATE_LABELS[s]}
          </option>
        ))}
      </select>

      {isDirty && (
        <button
          onClick={handleSave}
          disabled={mutation.isPending}
          className={`px-4 py-1.5 text-sm rounded font-medium transition-colors disabled:opacity-50 ${
            confirming
              ? 'bg-red-600 hover:bg-red-700 text-white'
              : 'bg-blue-600 hover:bg-blue-700 text-white'
          }`}
        >
          {mutation.isPending ? 'Saving…' : confirming ? 'Confirm?' : 'Save'}
        </button>
      )}

      {mutation.isError && (
        <span className="text-red-500 text-sm">Save failed — try again</span>
      )}
      {mutation.isSuccess && !isDirty && (
        <span className="text-green-600 text-sm">Saved</span>
      )}
    </div>
  )
}
