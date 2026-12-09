interface LineageProps {
  table?: string
  filter?: string
  formula?: string
  currency?: string
}

export default function DataLineage({ table, filter, formula, currency }: LineageProps) {
  if (!table && !formula) return null
  return (
    <details className="mt-2 text-xs text-gray-500 dark:text-gray-400">
      <summary className="cursor-pointer hover:text-gray-700 dark:hover:text-gray-300 select-none">
        ¿De dónde sale este número?
      </summary>
      <div className="mt-1 ml-3 space-y-0.5">
        {table && <div><span className="font-medium">Tabla:</span> {table}</div>}
        {filter && <div><span className="font-medium">Filtro:</span> {filter}</div>}
        {formula && <div><span className="font-medium">Fórmula:</span> <code className="bg-gray-100 dark:bg-gray-800 px-1 rounded">{formula}</code></div>}
        {currency && <div><span className="font-medium">Moneda:</span> {currency}</div>}
      </div>
    </details>
  )
}
