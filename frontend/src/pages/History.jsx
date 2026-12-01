import React, { useEffect, useState } from 'react'
import { getHistory } from '../services/api'

const ACTION_LABELS = {
  upload: 'Uploaded file',
  analyze: 'Ran analysis',
  refactor: 'Ran refactor',
  report: 'Generated report',
}

export default function History() {
  const [entries, setEntries] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    getHistory().then((res) => setEntries(res.data)).finally(() => setLoading(false))
  }, [])

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>History</h1>
          <p className="muted">Every analysis, refactor, and report you've run.</p>
        </div>
      </div>

      {loading && <p className="muted">Loading…</p>}

      {!loading && entries.length === 0 && (
        <div className="empty-card">
          <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className="muted">
            <circle cx="12" cy="12" r="10" />
            <polyline points="12 6 12 12 16 14" />
          </svg>
          <p>No activity recorded yet.</p>
        </div>
      )}

      {entries.length > 0 && (
        <div className="history-list">
          {entries.map((e) => (
            <div className="history-row" key={e.id}>
              <span className={`history-dot dot-${e.action}`} />
              <div className="history-row-content">
                <div className="history-row-title">{ACTION_LABELS[e.action] || e.action}</div>
                <div className="muted small">{e.detail}</div>
              </div>
              <div className="muted small" style={{ fontFamily: '"JetBrains Mono", monospace' }}>
                {new Date(e.created_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
