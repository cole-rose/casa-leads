import LogStream from '../components/LogStream'

export default function LogsPage() {
  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-6">Bot Logs</h1>
      <LogStream />
    </div>
  )
}
