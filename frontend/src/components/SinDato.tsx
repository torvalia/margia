export default function SinDato({ message }: { message?: string }) {
  return (
    <div className="flex items-center gap-2 text-sm text-gray-400 dark:text-gray-600 italic py-2">
      <span>⚠</span>
      <span>{message ?? 'Sin dato — no encontrado en la base de datos'}</span>
    </div>
  )
}
