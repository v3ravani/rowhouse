import { useRef, type ReactNode } from 'react'
import { Download, Image as ImageIcon } from 'lucide-react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { ComputedChart } from '../../types/api'
import { formatCompactNumber, formatNumber } from '../../utils/format'
import { exportChartAsPng, exportChartAsSvg } from './exportChart'

const PALETTES: Record<string, string[]> = {
  rowhouse: ['#405D70', '#8BA5B0', '#A3AA91', '#5D7067', '#7A8C99', '#B9C4BD'],
  slate: ['#202321', '#405D70', '#627988', '#8BA5B0', '#A9BAC2', '#CFD6D9'],
  sage: ['#4F604C', '#7C8B74', '#A3AA91', '#405D70', '#8BA5B0', '#C3C8B8'],
}

interface ChartRendererProps {
  chart: ComputedChart
  height?: number
  showExport?: boolean
  headerActions?: ReactNode
  subtitle?: string
}

const TOOLTIP_STYLE = {
  backgroundColor: '#FFFFFF',
  border: '1px solid #DADDD6',
  borderRadius: '6px',
  fontSize: '12px',
  color: '#202321',
  boxShadow: '0 2px 6px rgba(32, 35, 33, 0.06)',
}

export function ChartRenderer({
  chart,
  height = 280,
  showExport = false,
  headerActions,
  subtitle,
}: ChartRendererProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const { spec, data, series, x_key, y_key } = chart
  const colors = PALETTES[spec.palette] || PALETTES.rowhouse

  const renderVisualization = () => {
    if (!data || data.length === 0) {
      return (
        <div
          className="flex items-center justify-center text-[13px] text-ink-secondary"
          style={{ height }}
        >
          No data matches the current configuration or filters.
        </div>
      )
    }

    if (spec.chart_type === 'bar' || spec.chart_type === 'histogram') {
      return (
        <ResponsiveContainer width="100%" height={height}>
          <BarChart data={data} margin={{ top: 10, right: 16, left: 4, bottom: 20 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E8EAE3" vertical={false} />
            <XAxis
              dataKey={x_key}
              tick={{ fill: '#626862', fontSize: 11 }}
              axisLine={{ stroke: '#DADDD6' }}
              tickLine={false}
              interval="preserveStartEnd"
            />
            <YAxis
              tick={{ fill: '#626862', fontSize: 11 }}
              axisLine={false}
              tickLine={false}
              tickFormatter={(v) => formatCompactNumber(Number(v))}
              width={56}
            />
            <Tooltip
              contentStyle={TOOLTIP_STYLE}
              formatter={(value: unknown) => formatNumber(Number(value))}
            />
            {spec.show_legend && series.length > 1 && <Legend wrapperStyle={{ fontSize: 12 }} />}
            {series.map((s, idx) => (
              <Bar
                key={s}
                dataKey={s}
                fill={colors[idx % colors.length]}
                radius={[3, 3, 0, 0]}
                maxBarSize={48}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      )
    }

    if (spec.chart_type === 'horizontal_bar') {
      return (
        <ResponsiveContainer width="100%" height={height}>
          <BarChart data={data} layout="vertical" margin={{ top: 8, right: 20, left: 16, bottom: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E8EAE3" horizontal={false} />
            <XAxis
              type="number"
              tick={{ fill: '#626862', fontSize: 11 }}
              axisLine={{ stroke: '#DADDD6' }}
              tickLine={false}
              tickFormatter={(v) => formatCompactNumber(Number(v))}
            />
            <YAxis
              type="category"
              dataKey={x_key}
              tick={{ fill: '#202321', fontSize: 11 }}
              axisLine={false}
              tickLine={false}
              width={110}
            />
            <Tooltip
              contentStyle={TOOLTIP_STYLE}
              formatter={(value: unknown) => formatNumber(Number(value))}
            />
            <Bar dataKey={y_key} fill={colors[0]} radius={[0, 3, 3, 0]} maxBarSize={28} />
          </BarChart>
        </ResponsiveContainer>
      )
    }

    if (spec.chart_type === 'line') {
      return (
        <ResponsiveContainer width="100%" height={height}>
          <LineChart data={data} margin={{ top: 10, right: 16, left: 4, bottom: 16 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E8EAE3" vertical={false} />
            <XAxis
              dataKey={x_key}
              tick={{ fill: '#626862', fontSize: 11 }}
              axisLine={{ stroke: '#DADDD6' }}
              tickLine={false}
              minTickGap={20}
            />
            <YAxis
              tick={{ fill: '#626862', fontSize: 11 }}
              axisLine={false}
              tickLine={false}
              tickFormatter={(v) => formatCompactNumber(Number(v))}
              width={56}
            />
            <Tooltip
              contentStyle={TOOLTIP_STYLE}
              formatter={(value: unknown) => formatNumber(Number(value))}
            />
            {spec.show_legend && series.length > 1 && <Legend wrapperStyle={{ fontSize: 12 }} />}
            {series.map((s, idx) => (
              <Line
                key={s}
                type="monotone"
                dataKey={s}
                stroke={colors[idx % colors.length]}
                strokeWidth={2}
                dot={{ r: 2.5, fill: colors[idx % colors.length] }}
                activeDot={{ r: 4.5 }}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      )
    }

    if (spec.chart_type === 'area') {
      return (
        <ResponsiveContainer width="100%" height={height}>
          <AreaChart data={data} margin={{ top: 10, right: 16, left: 4, bottom: 16 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E8EAE3" vertical={false} />
            <XAxis
              dataKey={x_key}
              tick={{ fill: '#626862', fontSize: 11 }}
              axisLine={{ stroke: '#DADDD6' }}
              tickLine={false}
              minTickGap={20}
            />
            <YAxis
              tick={{ fill: '#626862', fontSize: 11 }}
              axisLine={false}
              tickLine={false}
              tickFormatter={(v) => formatCompactNumber(Number(v))}
              width={56}
            />
            <Tooltip
              contentStyle={TOOLTIP_STYLE}
              formatter={(value: unknown) => formatNumber(Number(value))}
            />
            {series.map((s, idx) => (
              <Area
                key={s}
                type="monotone"
                dataKey={s}
                stroke={colors[idx % colors.length]}
                fill={colors[idx % colors.length]}
                fillOpacity={0.14}
                strokeWidth={2}
              />
            ))}
          </AreaChart>
        </ResponsiveContainer>
      )
    }

    if (spec.chart_type === 'donut') {
      return (
        <ResponsiveContainer width="100%" height={height}>
          <PieChart>
            <Pie
              data={data}
              dataKey={y_key}
              nameKey={x_key}
              cx="50%"
              cy="50%"
              innerRadius="54%"
              outerRadius="78%"
              paddingAngle={2}
              stroke="#FFFFFF"
              strokeWidth={1.5}
            >
              {data.map((entry, idx) => (
                <Cell key={`${String(entry[x_key])}-${idx}`} fill={colors[idx % colors.length]} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={TOOLTIP_STYLE}
              formatter={(value: unknown) => formatNumber(Number(value))}
            />
            {spec.show_legend && <Legend wrapperStyle={{ fontSize: 12 }} />}
          </PieChart>
        </ResponsiveContainer>
      )
    }

    if (spec.chart_type === 'scatter') {
      return (
        <ResponsiveContainer width="100%" height={height}>
          <ScatterChart margin={{ top: 10, right: 16, left: 4, bottom: 16 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E8EAE3" />
            <XAxis
              type="number"
              dataKey="x"
              name={spec.x_label || spec.x || 'X'}
              tick={{ fill: '#626862', fontSize: 11 }}
              axisLine={{ stroke: '#DADDD6' }}
              tickLine={false}
              tickFormatter={(v) => formatCompactNumber(Number(v))}
            />
            <YAxis
              type="number"
              dataKey="y"
              name={spec.y_label || spec.y || 'Y'}
              tick={{ fill: '#626862', fontSize: 11 }}
              axisLine={false}
              tickLine={false}
              tickFormatter={(v) => formatCompactNumber(Number(v))}
              width={56}
            />
            <Tooltip
              cursor={{ strokeDasharray: '3 3' }}
              contentStyle={TOOLTIP_STYLE}
              formatter={(value: unknown) => formatNumber(Number(value))}
            />
            <Scatter data={data} fill={colors[0]} fillOpacity={0.72} />
          </ScatterChart>
        </ResponsiveContainer>
      )
    }

    return null
  }

  return (
    <div ref={containerRef} className="min-w-0 max-w-full overflow-hidden rounded-[8px] border border-border bg-surface p-4 flex flex-col">
      <div className="mb-3 flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="truncate text-[14px] font-semibold text-ink">{spec.title}</h3>
          {subtitle && <p className="mt-0.5 text-xs text-ink-secondary">{subtitle}</p>}
        </div>
        <div className="flex items-center gap-1 shrink-0">
          {showExport && data.length > 0 && (
            <>
              <button
                type="button"
                title="Export chart as PNG"
                aria-label="Export chart as PNG"
                onClick={() => void exportChartAsPng(containerRef.current, spec.title)}
                className="rounded-[4px] p-1.5 text-ink-secondary hover:bg-muted hover:text-ink"
              >
                <ImageIcon className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                title="Export chart as SVG"
                aria-label="Export chart as SVG"
                onClick={() => exportChartAsSvg(containerRef.current, spec.title)}
                className="rounded-[4px] p-1.5 text-ink-secondary hover:bg-muted hover:text-ink"
              >
                <Download className="h-3.5 w-3.5" />
              </button>
            </>
          )}
          {headerActions}
        </div>
      </div>
      <div className="w-full min-w-0">{renderVisualization()}</div>
    </div>
  )
}
