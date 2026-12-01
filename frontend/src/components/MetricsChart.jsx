import React from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

export default function MetricsChart({ before, after }) {
  const data = [
    { metric: 'Maintainability', Before: before.maintainability_index, After: after.maintainability_index },
    { metric: 'Cyclomatic Cx', Before: before.avg_cyclomatic_complexity, After: after.avg_cyclomatic_complexity },
    { metric: 'Lines of Code', Before: before.lines_of_code, After: after.lines_of_code },
    { metric: 'Coupling', Before: before.coupling_estimate, After: after.coupling_estimate },
  ]

  return (
    <ResponsiveContainer width="100%" height={280}>
      <BarChart data={data} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#2E2D29" />
        <XAxis dataKey="metric" stroke="#969083" fontSize={12} tickLine={false} />
        <YAxis stroke="#969083" fontSize={12} tickLine={false} />
        <Tooltip contentStyle={{ background: '#1C1C19', border: '1px solid #2E2D29', borderRadius: '6px', color: '#F4F0E8', fontSize: '13px' }} />
        <Legend wrapperStyle={{ fontSize: '12px', color: '#969083' }} />
        <Bar dataKey="Before" fill="#B33F37" radius={[4, 4, 0, 0]} />
        <Bar dataKey="After" fill="#769372" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  )
}
