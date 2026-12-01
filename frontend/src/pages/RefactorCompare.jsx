import React, { useState } from 'react'
import { useParams } from 'react-router-dom'
import DiffView from '../components/DiffView.jsx'
import MetricsChart from '../components/MetricsChart.jsx'
import { compareMetrics, downloadPdfReport, getFile, refactorFile } from '../services/api'

const COMPLEXITY_ORDER = {
  'O(1)': 1,
  'O(log n)': 2,
  'O(n)': 3,
  'O(n log n)': 4,
  'O(n^2)': 5,
  'O(n^3)': 6,
  'O(2^n)': 7,
}

function getComplexityBadgeClass(c) {
  if (!c || c === 'O(1)') return 'badge-optimal'
  if (c === 'O(log n)' || c === 'O(n)') return 'badge-good'
  if (c === 'O(n log n)') return 'badge-moderate'
  return 'badge-heavy'
}

function getComplexityStatus(before, after) {
  const bRank = COMPLEXITY_ORDER[before] || 3
  const aRank = COMPLEXITY_ORDER[after] || 3
  if (aRank < bRank) {
    return { text: 'Complexity Reduced', cls: 'status-improved' }
  }
  if (aRank > bRank) {
    return { text: 'Complexity Increased', cls: 'status-increased' }
  }
  return {
    text: after === 'O(1)' ? 'Optimal Complexity' : 'Complexity Preserved',
    cls: 'status-neutral',
  }
}

function getTimeDescription(val) {
  switch (val) {
    case 'O(1)':
      return 'Constant time — execution speed is independent of input scale.'
    case 'O(log n)':
      return 'Logarithmic time — highly efficient division or binary search structure.'
    case 'O(n)':
      return 'Linear time — execution scales proportionally with input length.'
    case 'O(n log n)':
      return 'Linearithmic time — efficient sorting or divide-and-conquer approach.'
    case 'O(n^2)':
      return 'Quadratic time — nested iteration across input elements.'
    case 'O(n^3)':
      return 'Cubic time — three levels of nested iterations.'
    case 'O(2^n)':
      return 'Exponential time — branching recursive calls without memoization.'
    default:
      return 'Estimated asymptotic time complexity.'
  }
}

function getSpaceDescription(val) {
  switch (val) {
    case 'O(1)':
      return 'In-place memory footprint — scalar variables only, optimal auxiliary footprint.'
    case 'O(n)':
      return 'Linear auxiliary memory — scales with collections or recursion call stack depth.'
    case 'O(n^2)':
      return 'Quadratic auxiliary memory — allocates 2D matrix or nested collections.'
    default:
      return 'Estimated auxiliary memory requirements.'
  }
}

export default function RefactorCompare() {
  const { fileId } = useParams()
  const [file, setFile] = useState(null)
  const [refactor, setRefactor] = useState(null)
  const [metrics, setMetrics] = useState(null)
  const [view, setView] = useState('diff') // diff | code | explanation | metrics
  const [busy, setBusy] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [error, setError] = useState('')

  async function handleDownloadReport() {
    setDownloading(true)
    setError('')
    try {
      await downloadPdfReport(fileId, file?.filename)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to download PDF report.')
    } finally {
      setDownloading(false)
    }
  }

  async function runRefactor() {
    setBusy(true)
    setError('')
    try {
      const fileRes = await getFile(fileId)
      setFile(fileRes.data)

      const refactorRes = await refactorFile(fileId, {})
      setRefactor(refactorRes.data)

      const metricsRes = await compareMetrics(fileId)
      setMetrics(metricsRes.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Refactor failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Refactor{file ? `: ${file.filename}` : ''}</h1>
          <p className="muted">Plan → generate → validate → compare, in one step.</p>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          {refactor && (
            <button className="btn btn-ghost" onClick={handleDownloadReport} disabled={downloading}>
              {downloading ? 'Downloading…' : 'Download PDF report'}
            </button>
          )}
          <button className="btn btn-primary" onClick={runRefactor} disabled={busy}>
            {busy ? 'Working…' : refactor ? 'Re-run refactor' : 'Run refactor'}
          </button>
        </div>
      </div>

      {error && <div className="error-box">{error}</div>}
      {busy && <div className="loading-inline"><div className="spinner" /> Planning, generating, and validating…</div>}

      {refactor && (
        <>
          <div className="badge-row">
            <span className={`badge ${refactor.is_syntax_valid ? 'badge-good' : 'badge-bad'}`}>
              Syntax: {refactor.is_syntax_valid ? 'valid' : 'invalid'}
            </span>
            <span className="badge badge-neutral">Backend: {refactor.generator_backend}</span>
            <span className="badge badge-neutral">{refactor.plan.length} operation(s) applied</span>
          </div>

          <div className="tabs">
            {['diff', 'code', 'explanation', 'metrics'].map((t) => (
              <div key={t} className={`tab ${view === t ? 'tab-active' : ''}`} onClick={() => setView(t)}>
                {t[0].toUpperCase() + t.slice(1)}
              </div>
            ))}
          </div>

          {view === 'diff' && file && <DiffView before={file.original_source} after={refactor.refactored_code} />}

          {view === 'code' && <pre className="code-block">{refactor.refactored_code}</pre>}

          {view === 'explanation' && (
            <div className="summary-box">
              <p>{refactor.explanation}</p>
              <h3>Plan applied</h3>
              <ul>
                {refactor.plan.map((op, i) => (
                  <li key={i}><b>{op.op_type.replaceAll('_', ' ')}</b> on {op.target} — {op.reason}</li>
                ))}
              </ul>
            </div>
          )}


          {view === 'metrics' && metrics && (() => {
            const timeBefore = metrics.time_complexity_before || metrics.before?.time_complexity || 'O(1)'
            const timeAfter = metrics.time_complexity_after || metrics.after?.time_complexity || 'O(1)'
            const spaceBefore = metrics.space_complexity_before || metrics.before?.space_complexity || 'O(1)'
            const spaceAfter = metrics.space_complexity_after || metrics.after?.space_complexity || 'O(1)'

            const timeStatus = getComplexityStatus(timeBefore, timeAfter)
            const spaceStatus = getComplexityStatus(spaceBefore, spaceAfter)

            return (
              <div className="metrics-container">
                <div className="complexity-grid">
                  <div className="complexity-card">
                    <div className="complexity-header">
                      <div className="complexity-title-group">
                        <span className="complexity-icon">T</span>
                        <span className="complexity-title">Time Complexity</span>
                      </div>
                      <span className={`complexity-status ${timeStatus.cls}`}>{timeStatus.text}</span>
                    </div>
                    <div className="complexity-body">
                      <div className="complexity-step">
                        <span className="complexity-label">Original</span>
                        <span className={`complexity-badge ${getComplexityBadgeClass(timeBefore)}`}>{timeBefore}</span>
                      </div>
                      <div className="complexity-arrow">→</div>
                      <div className="complexity-step">
                        <span className="complexity-label">Refactored</span>
                        <span className={`complexity-badge ${getComplexityBadgeClass(timeAfter)}`}>{timeAfter}</span>
                      </div>
                    </div>
                    <div className="complexity-description">
                      {getTimeDescription(timeAfter)}
                    </div>
                  </div>

                  <div className="complexity-card">
                    <div className="complexity-header">
                      <div className="complexity-title-group">
                        <span className="complexity-icon">S</span>
                        <span className="complexity-title">Space Complexity</span>
                      </div>
                      <span className={`complexity-status ${spaceStatus.cls}`}>{spaceStatus.text}</span>
                    </div>
                    <div className="complexity-body">
                      <div className="complexity-step">
                        <span className="complexity-label">Original</span>
                        <span className={`complexity-badge ${getComplexityBadgeClass(spaceBefore)}`}>{spaceBefore}</span>
                      </div>
                      <div className="complexity-arrow">→</div>
                      <div className="complexity-step">
                        <span className="complexity-label">Refactored</span>
                        <span className={`complexity-badge ${getComplexityBadgeClass(spaceAfter)}`}>{spaceAfter}</span>
                      </div>
                    </div>
                    <div className="complexity-description">
                      {getSpaceDescription(spaceAfter)}
                    </div>
                  </div>
                </div>

                <div className="metrics-chart-card">
                  <h3>Structural & Quality Metrics Comparison</h3>
                  <MetricsChart before={metrics.before} after={metrics.after} />
                </div>

                <div className="metrics-footer">
                  <span className="muted">
                    Code smell reduction:{' '}
                    <b style={{ color: 'var(--add)', fontFamily: 'JetBrains Mono, monospace' }}>
                      {metrics.smell_reduction_percentage}%
                    </b>
                  </span>
                  <span className="muted" style={{ fontSize: '12px' }}>
                    Radon &amp; Lizard Static Analysis Engine
                  </span>
                </div>
              </div>
            )
          })()}
        </>
      )}
    </div>
  )
}
