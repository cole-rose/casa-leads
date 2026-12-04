import { useEffect, useRef, useState } from 'react'
import { sseLogsUrl } from '../api/client'

export default function LogStream() {
  const [lines, setLines] = useState<string[]>([])
  const [connected, setConnected] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const es = new EventSource(sseLogsUrl())
    es.onopen = () => setConnected(true)
    es.onmessage = (e: MessageEvent<string>) => {
      setLines((prev) => [...prev.slice(-499), e.data])
    }
    es.onerror = () => {
      setConnected(false)
    }
    return () => es.close()
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [lines])

  return (
    <div>
      <div className="flex items-center gap-2 mb-3">
        <span
          className={`w-2 h-2 rounded-full ${connected ? 'bg-green-500' : 'bg-yellow-400'}`}
        />
        <span className="text-sm text-gray-500">
          {connected ? 'Live' : 'Connecting…'}
        </span>
      </div>
      <pre className="bg-gray-950 text-green-300 text-xs rounded-lg p-4 overflow-auto h-[70vh] font-mono leading-5">
        {lines.length === 0 ? 'Waiting for log data…' : lines.join('\n')}
        <div ref={bottomRef} />
      </pre>
    </div>
  )
}
