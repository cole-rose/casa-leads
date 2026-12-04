import { Link, useLocation } from 'react-router-dom'

export default function NavBar() {
  const { pathname } = useLocation()

  const cls = (path: string) =>
    `px-3 py-1.5 rounded text-sm font-medium transition-colors ${
      pathname === path
        ? 'bg-blue-100 text-blue-800'
        : 'text-gray-600 hover:text-gray-900 hover:bg-gray-100'
    }`

  return (
    <nav className="bg-white border-b border-gray-200 px-4 sticky top-0 z-10">
      <div className="max-w-6xl mx-auto flex items-center h-14 gap-2">
        <span className="font-semibold text-gray-800 mr-6">🏡 Rental Leads</span>
        <Link to="/" className={cls('/')}>Leads</Link>
        <Link to="/logs" className={cls('/logs')}>Logs</Link>
      </div>
    </nav>
  )
}
