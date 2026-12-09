import clsx from 'clsx'

const MAP: Record<string, string> = {
  nueva: 'badge-nueva',
  en_revision: 'badge-revision',
  resuelta: 'badge-resuelta',
  descartada: 'badge-descartada',
  borrador: 'bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300',
  aprobado: 'badge-resuelta',
  rechazado: 'bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200',
  sin_dato: 'bg-gray-100 text-gray-500 dark:bg-gray-800 dark:text-gray-500',
}

const LABELS: Record<string, string> = {
  nueva: 'Nueva',
  en_revision: 'En revisión',
  resuelta: 'Resuelta',
  descartada: 'Descartada',
  borrador: 'Borrador',
  aprobado: 'Aprobado',
  rechazado: 'Rechazado',
  sin_dato: 'Sin dato',
}

export default function StatusBadge({ status }: { status: string }) {
  return (
    <span className={clsx('px-2 py-0.5 rounded-full text-xs font-medium', MAP[status] ?? 'bg-gray-100 text-gray-600')}>
      {LABELS[status] ?? status}
    </span>
  )
}
