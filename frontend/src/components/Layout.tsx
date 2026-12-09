import { useState } from 'react'
import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard, TrendingDown, ArrowUpCircle, Percent,
  LineChart, FileText, MessageSquare, Database, Settings,
  Moon, Sun, Menu, X, ChevronRight
} from 'lucide-react'
import clsx from 'clsx'

const NAV = [
  { to: '/', icon: LayoutDashboard, label: 'Inicio' },
  { to: '/alertas', icon: TrendingDown, label: '¿Qué pide atención?' },
  { to: '/costos', icon: ArrowUpCircle, label: 'Alzas de Costo' },
  { to: '/descuentos', icon: Percent, label: 'Descuentos' },
  { to: '/fichas', icon: LineChart, label: 'Fichas de Tendencia' },
  { to: '/simulador', icon: TrendingDown, label: 'Simulador' },
  { to: '/chat', icon: MessageSquare, label: 'Pregúntale a los Datos' },
  { to: '/borradores', icon: FileText, label: 'Borradores' },
  { to: '/reportes', icon: FileText, label: 'Reportes' },
  { to: '/mis-datos', icon: Database, label: 'Mis Datos' },
  { to: '/politica', icon: Settings, label: 'Política' },
]

function ThemeToggle() {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains('dark'))
  const toggle = () => {
    const next = !dark
    setDark(next)
    document.documentElement.classList.toggle('dark', next)
    localStorage.setItem('margia-theme', next ? 'dark' : 'light')
  }
  return (
    <button onClick={toggle} className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors" aria-label="Cambiar tema">
      {dark ? <Sun size={18} /> : <Moon size={18} />}
    </button>
  )
}

export default function Layout({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false)

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className={clsx(
        'fixed inset-y-0 left-0 z-30 w-64 flex flex-col bg-white dark:bg-gray-900 border-r transition-transform',
        open ? 'translate-x-0' : '-translate-x-full',
        'lg:relative lg:translate-x-0'
      )}>
        <div className="flex items-center gap-3 px-5 py-4 border-b">
          <div className="w-8 h-8 rounded-lg bg-brand-600 flex items-center justify-center text-white font-bold text-sm">M</div>
          <div>
            <div className="font-semibold text-sm">Margia</div>
            <div className="text-xs text-gray-500 dark:text-gray-400">Centro de Mando</div>
          </div>
          <button className="ml-auto lg:hidden" onClick={() => setOpen(false)}><X size={18} /></button>
        </div>

        <nav className="flex-1 overflow-y-auto py-3 px-2 space-y-0.5">
          {NAV.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              onClick={() => setOpen(false)}
              className={({ isActive }) => clsx(
                'flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors',
                isActive
                  ? 'bg-brand-50 dark:bg-brand-900/30 text-brand-700 dark:text-brand-300 font-medium'
                  : 'text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800'
              )}
            >
              <Icon size={16} />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="p-3 border-t text-xs text-gray-400 dark:text-gray-600">
          TORVALIA · Solo lectura
        </div>
      </aside>

      {/* Overlay */}
      {open && <div className="fixed inset-0 z-20 bg-black/40 lg:hidden" onClick={() => setOpen(false)} />}

      {/* Main */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <header className="flex items-center gap-3 px-4 py-3 bg-white dark:bg-gray-900 border-b flex-shrink-0">
          <button className="lg:hidden p-2" onClick={() => setOpen(true)}><Menu size={18} /></button>
          <div className="flex-1" />
          <ThemeToggle />
          <div className="text-xs text-gray-500 dark:text-gray-400">
            Hoy: {new Date().toLocaleDateString('es-MX', { year: 'numeric', month: 'short', day: 'numeric' })}
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-6">
          {children}
        </main>
      </div>
    </div>
  )
}
