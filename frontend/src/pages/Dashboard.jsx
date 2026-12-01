import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { deleteFile, listFiles } from '../services/api'

export default function Dashboard() {
  const [files, setFiles] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [deletingId, setDeletingId] = useState(null)

  useEffect(() => {
    listFiles()
      .then((res) => setFiles(res.data))
      .catch(() => setError('Could not load files.'))
      .finally(() => setLoading(false))
  }, [])

  async function handleDelete(fileId, filename) {
    if (!window.confirm(`Are you sure you want to delete "${filename}"? This will permanently delete the file and all its refactoring history.`)) {
      return
    }
    setDeletingId(fileId)
    setError('')
    try {
      await deleteFile(fileId)
      setFiles((prev) => prev.filter((f) => f.id !== fileId))
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to delete file.')
    } finally {
      setDeletingId(null)
    }
  }

  const pythonCount = files.filter(f => f.language === 'python').length
  const javaCount = files.filter(f => f.language === 'java').length

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Dashboard</h1>
          <p className="muted">Your uploaded files and their refactoring status.</p>
        </div>
        <Link to="/upload" className="btn btn-primary">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M12 5v14M5 12h14" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          Upload code
        </Link>
      </div>

      {loading && <p className="muted">Loading…</p>}
      {error && <div className="error-box">{error}</div>}

      {!loading && files.length > 0 && (
        <div className="stat-row" style={{ marginBottom: 28 }}>
          <div className="stat-card">
            <div className="stat-value">{files.length}</div>
            <div className="stat-label">Total Codebases</div>
          </div>
          <div className="stat-card">
            <div className="stat-value">{pythonCount}</div>
            <div className="stat-label">Python Files</div>
          </div>
          <div className="stat-card">
            <div className="stat-value">{javaCount}</div>
            <div className="stat-label">Java Files</div>
          </div>
        </div>
      )}

      {!loading && files.length === 0 && (
        <div className="empty-card">
          <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className="muted">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
            <polyline points="14 2 14 8 20 8" />
            <line x1="12" y1="18" x2="12" y2="12" />
            <line x1="9" y1="15" x2="15" y2="15" />
          </svg>
          <p>No files uploaded yet.</p>
          <Link to="/upload" className="btn btn-primary">Upload your first file</Link>
        </div>
      )}

      <div className="card-grid">
        {files.map((f) => (
          <div className="file-card" key={f.id}>
            <div className="file-card-head">
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <span className="lang-badge">{f.language}</span>
                <span className="muted small">{new Date(f.uploaded_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}</span>
              </div>
              <button
                className="btn-icon-danger"
                title={`Delete ${f.filename}`}
                aria-label={`Delete ${f.filename}`}
                onClick={() => handleDelete(f.id, f.filename)}
                disabled={deletingId === f.id}
              >
                {deletingId === f.id ? (
                  <span className="spinner" style={{ width: 13, height: 13, borderWidth: 1.5 }} />
                ) : (
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                    <line x1="10" y1="11" x2="10" y2="17" />
                    <line x1="14" y1="11" x2="14" y2="17" />
                  </svg>
                )}
              </button>
            </div>
            <h3>{f.filename}</h3>
            <div className="file-card-actions">
              <Link to={`/files/${f.id}/analysis`} className="btn btn-ghost">Analyze</Link>
              <Link to={`/files/${f.id}/refactor`} className="btn btn-primary" style={{ padding: '6px 12px' }}>Refactor</Link>
              <Link to={`/files/${f.id}/modify`} className="btn btn-ghost">Modify</Link>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
