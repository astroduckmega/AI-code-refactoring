import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { analyzeFile, getFile, listAnalyses } from '../services/api'

const SEVERITY_COLOR = { high: '#B33F37', medium: '#D4973B', low: '#769372' }

export default function AnalysisReport() {
  const { fileId } = useParams()
  const [file, setFile] = useState(null)
  const [analysis, setAnalysis] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  async function load() {
    setLoading(true)
    setError('')
    try {
      const [fileRes, analysesRes] = await Promise.all([getFile(fileId), listAnalyses(fileId)])
      setFile(fileRes.data)
      setAnalysis(analysesRes.data[0] || null)
    } catch (err) {
      setError('Could not load analysis.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [fileId])

  async function rerun() {
    setLoading(true)
    try {
      await analyzeFile(fileId)
      await load()
    } finally {
      setLoading(false)
    }
  }

  if (loading && !analysis) return <div className="page"><p className="muted">Loading…</p></div>
  if (error) return <div className="page"><div className="error-box">{error}</div></div>
  if (!analysis) {
    return (
      <div className="page">
        <div className="empty-card">
          <p>No analysis yet for this file.</p>
          <button className="btn btn-primary" onClick={rerun}>Run analysis</button>
        </div>
      </div>
    )
  }

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>{file?.filename}</h1>
          <p className="muted">{file?.language} · {analysis.smell_count} smell(s) detected</p>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          <button className="btn btn-ghost" onClick={rerun}>Re-run analysis</button>
          <Link to={`/files/${fileId}/modify`} className="btn btn-ghost">Modify code</Link>
          <Link to={`/files/${fileId}/refactor`} className="btn btn-primary">Refactor this file</Link>
        </div>
      </div>

      <div className="stat-row">
        <div className="stat-card">
          <div className="stat-value">{analysis.ast_summary.functions.length}</div>
          <div className="stat-label">Functions</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{analysis.ast_summary.classes.length}</div>
          <div className="stat-label">Classes</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{analysis.ast_summary.total_lines}</div>
          <div className="stat-label">Lines of code</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{analysis.dfg_summary.variables_tracked}</div>
          <div className="stat-label">Variables tracked (DFG)</div>
        </div>
      </div>

      <h2 className="section-title">Detected code smells</h2>
      <div className="smell-list">
        {analysis.smells.map((s) => (
          <div className="smell-row" key={s.id}>
            <span className="severity-dot" style={{ background: SEVERITY_COLOR[s.severity] }} />
            <div className="smell-row-content">
              <div className="smell-row-title">
                {s.smell_type.replaceAll('_', ' ')} <span className="muted small">— {s.location}</span>
              </div>
              <div className="muted small">{s.message}</div>
            </div>
            <span className="op-badge">{s.suggested_operation.replaceAll('_', ' ')}</span>
          </div>
        ))}
        {analysis.smells.length === 0 && <p className="muted">No smells detected — this file looks clean.</p>}
      </div>
    </div>
  )
}
