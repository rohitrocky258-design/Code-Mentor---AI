import {
  Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'

const AXIS = { stroke: 'var(--c-subtle)', fontSize: 11, tickLine: false, axisLine: false }
const GRID = { stroke: 'var(--c-grid)', strokeDasharray: '0', vertical: false }

function TooltipBox({ active, payload, label, unit = '', labelFormatter }) {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-md border border-line bg-surface-2 px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-medium text-fg">{labelFormatter ? labelFormatter(label, payload) : label}</p>
      {payload.map((p) => (
        <p key={p.dataKey} className="flex items-center gap-2 text-muted">
          <span className="size-2 rounded-sm" style={{ background: p.color || p.fill }} />
          {p.name}: <span className="font-medium text-fg">{p.value ?? '—'}{unit}</span>
        </p>
      ))}
    </div>
  )
}

/** Horizontal bars — e.g. mastery % per topic. Single series, so no legend. */
export function HBarChart({ data, dataKey, nameKey = 'name', unit = '%', max = 100, height }) {
  const h = height || Math.max(120, data.length * 34 + 24)
  return (
    <ResponsiveContainer width="100%" height={h}>
      <BarChart data={data} layout="vertical" margin={{ left: 4, right: 24, top: 4, bottom: 4 }} barCategoryGap={8}>
        <CartesianGrid {...GRID} horizontal={false} vertical />
        <XAxis type="number" domain={[0, max]} {...AXIS} tickFormatter={(v) => `${v}${unit}`} />
        <YAxis type="category" dataKey={nameKey} width={120} {...AXIS} tick={{ fill: 'var(--c-muted)', fontSize: 12 }} />
        <Tooltip cursor={{ fill: 'var(--c-surface-3)' }} content={<TooltipBox unit={unit} />} />
        <Bar dataKey={dataKey} name="Mastery" fill="var(--c-series-1)" radius={[0, 4, 4, 0]} maxBarSize={16} />
      </BarChart>
    </ResponsiveContainer>
  )
}

/** Vertical bars over time; up to two series with a legend rendered by the caller. */
export function TimeBarChart({ data, series, xKey = 'label', height = 220 }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ left: -16, right: 8, top: 8, bottom: 0 }} barGap={2}>
        <CartesianGrid {...GRID} />
        <XAxis dataKey={xKey} {...AXIS} interval="preserveStartEnd" minTickGap={12} />
        <YAxis allowDecimals={false} {...AXIS} />
        <Tooltip cursor={{ fill: 'var(--c-surface-3)' }} content={<TooltipBox labelFormatter={(l, p) => p?.[0]?.payload?.date || l} />} />
        {series.map((s, i) => (
          <Bar key={s.key} dataKey={s.key} name={s.name} fill={`var(--c-series-${i + 1})`} radius={[4, 4, 0, 0]} maxBarSize={22} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  )
}

export function TimeLineChart({ data, dataKey, name, xKey = 'date', height = 220 }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ left: -16, right: 12, top: 8, bottom: 0 }}>
        <CartesianGrid {...GRID} />
        <XAxis dataKey={xKey} {...AXIS} minTickGap={28} tickFormatter={(d) => d.slice(5)} />
        <YAxis allowDecimals={false} {...AXIS} />
        <Tooltip cursor={{ stroke: 'var(--c-border-strong)' }} content={<TooltipBox />} />
        <Line type="stepAfter" dataKey={dataKey} name={name} stroke="var(--c-series-1)" strokeWidth={2} dot={false}
          activeDot={{ r: 4, stroke: 'var(--c-surface)', strokeWidth: 2 }} />
      </LineChart>
    </ResponsiveContainer>
  )
}

export function Legend({ items }) {
  return (
    <div className="flex flex-wrap gap-4 text-xs text-muted">
      {items.map((it, i) => (
        <span key={it} className="flex items-center gap-1.5"><span className="size-2.5 rounded-sm" style={{ background: `var(--c-series-${i + 1})` }} />{it}</span>
      ))}
    </div>
  )
}
