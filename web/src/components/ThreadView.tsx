import type { ThreadMessage } from '../types/api'

export default function ThreadView({ messages }: { messages: ThreadMessage[] }) {
  if (messages.length === 0) {
    return <p className="text-gray-400 text-sm italic">No conversation thread found.</p>
  }

  return (
    <div className="space-y-3">
      {messages.map((msg, i) => (
        <div
          key={i}
          className={`flex ${msg.role === 'assistant' ? 'justify-start' : 'justify-end'}`}
        >
          <div
            className={`max-w-[80%] rounded-lg px-4 py-3 text-sm whitespace-pre-wrap break-words ${
              msg.role === 'assistant'
                ? 'bg-white border border-gray-200 text-gray-800'
                : 'bg-blue-600 text-white'
            }`}
          >
            <span
              className={`block text-xs mb-1 font-semibold ${
                msg.role === 'assistant' ? 'text-gray-400' : 'text-blue-200'
              }`}
            >
              {msg.role === 'assistant' ? 'Bot' : 'Lead'}
            </span>
            {msg.content}
          </div>
        </div>
      ))}
    </div>
  )
}
