export function fmtMXN(n: number | null | undefined): string {
  if (n == null) return 'Sin dato'
  return new Intl.NumberFormat('es-MX', { style: 'currency', currency: 'MXN', minimumFractionDigits: 0 }).format(n)
}

export function fmtPct(n: number | null | undefined): string {
  if (n == null) return 'Sin dato'
  return `${n.toFixed(1)}%`
}

export function fmtDate(d: string | null | undefined): string {
  if (!d) return 'Sin dato'
  try {
    return new Date(d).toLocaleDateString('es-MX', { year: 'numeric', month: 'short', day: 'numeric' })
  } catch {
    return d
  }
}

export function todayMX(): string {
  return new Date().toLocaleDateString('es-MX', { year: 'numeric', month: 'long', day: 'numeric' })
}
