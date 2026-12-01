import React, { useCallback, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { analyzeFile, uploadFile } from '../services/api'

export default function Upload() {
  const navigate = useNavigate()
  const [dragOver, setDragOver] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [fileName, setFileName] = useState('')

  const handleFile = useCallback(async (file) => {
    if (!file) return
    setFileName(file.name)
    setError('')
    setBusy(true)
    try {
      const uploadRes = await uploadFile(file)
      const fileId = uploadRes.data.id
      await analyzeFile(fileId)
      navigate(`/files/${fileId}/analysis`)
    } catch (err) {
      setError(err.response?.data?.detail || 'Upload failed.')
    } finally {
      setBusy(false)
    }
  }, [navigate])

  function onDrop(e) {
    e.preventDefault()
    setDragOver(false)
    handleFile(e.dataTransfer.files?.[0])
  }

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Upload source code</h1>
          <p className="muted">Supports .py and .java today — architecture is extensible to more languages.</p>
        </div>
      </div>

      <div
        className={`dropzone ${dragOver ? 'dropzone-active' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setDragOver(true) }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
      >
        <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
          <path d="M12 16V4m0 0-4 4m4-4 4 4" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M4 16v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        <p>Drag &amp; drop a file here, or</p>
        <label className="btn btn-primary file-input-label">
          Browse files
          <input
            type="file"
            accept=".py,.java"
            style={{ display: 'none' }}
            onChange={(e) => handleFile(e.target.files?.[0])}
          />
        </label>
        {fileName && <p className="muted small" style={{ color: 'var(--text)' }}>Selected: <b>{fileName}</b></p>}
        <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
          <span className="lang-badge">.py Python</span>
          <span className="lang-badge">.java Java</span>
        </div>
      </div>

      {busy && <div className="loading-inline"><div className="spinner" /> Uploading &amp; analyzing…</div>}
      {error && <div className="error-box">{error}</div>}
    </div>
  )
}
