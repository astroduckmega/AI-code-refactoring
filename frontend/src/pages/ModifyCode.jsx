import React, { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import CodeEditor from '../components/CodeEditor.jsx'
import DiffView from '../components/DiffView.jsx'
import { getFile, modifyFile, uploadFile } from '../services/api'

export default function ModifyCode() {
  const { fileId } = useParams()
  const [file, setFile] = useState(null)
  const [code, setCode] = useState('')          // the editable buffer
  const [dirty, setDirty] = useState(false)      // true once the user hand-edits the buffer
  const [featureDescription, setFeatureDescription] = useState('')
  const [result, setResult] = useState(null)     // latest modify result from the API
  const [view, setView] = useState('editor')     // editor | diff | explanation
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [savedMessage, setSavedMessage] = useState('')

  useEffect(() => {
    getFile(fileId).then((res) => {
      setFile(res.data)
      setCode(res.data.original_source)
    })
  }, [fileId])

  function handleEdit(newCode) {
    setCode(newCode)
    setDirty(true)
    setSavedMessage('')
  }

  // AI-assisted change: describe what you want, the current buffer (manual
  // edits included) is sent as the base to modify.
  async function applyWithAI() {
    if (!featureDescription.trim()) return
    setBusy(true)
    setError('')
    try {
      const res = await modifyFile(fileId, {
        feature_description: featureDescription,
        base_source: code,
      })
      setResult(res.data)
      setCode(res.data.refactored_code)
      setDirty(false)
      setView('diff')
    } catch (err) {
      setError(err.response?.data?.detail || 'Modification failed.')
    } finally {
      setBusy(false)
    }
  }

  // Manual-only edit: no AI involved, just persist the hand-edited buffer
  // as a new file so it flows through the same analyze/refactor pipeline.
  async function saveManualEdit() {
    setBusy(true)
    setError('')
    setSavedMessage('')
    try {
      const blob = new Blob([code], { type: 'text/plain' })
      const ext = file.language === 'python' ? 'py' : file.language === 'java' ? 'java' : 'txt'
      const newFile = new File([blob], `edited_${file.filename}`.replace(/\.\w+$/, `.${ext}`), { type: 'text/plain' })
      await uploadFile(newFile)
      setSavedMessage('Saved as a new file — find it on the Dashboard.')
      setDirty(false)
    } catch (err) {
      setError(err.response?.data?.detail || 'Save failed.')
    } finally {
      setBusy(false)
    }
  }

  if (!file) return <div className="page"><p className="muted">Loading…</p></div>

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Modify: {file.filename}</h1>
          <p className="muted">Edit the code directly, or describe a change and let AI apply it.</p>
        </div>
      </div>

      <div className="modify-grid">
        <div>
          <h2 className="section-title" style={{ marginTop: 0 }}>Code</h2>
          <CodeEditor value={code} onChange={handleEdit} language={file.language} />
          <div style={{ display: 'flex', gap: 10, marginTop: 12 }}>
            <button className="btn btn-ghost" onClick={saveManualEdit} disabled={busy || !dirty}>
              Save manual edit as new file
            </button>
            {dirty && <span className="muted small" style={{ alignSelf: 'center' }}>Unsaved changes</span>}
          </div>
          {savedMessage && <div className="summary-box" style={{ marginTop: 12 }}>{savedMessage}</div>}
        </div>

        <div>
          <h2 className="section-title" style={{ marginTop: 0 }}>Describe a change</h2>
          <textarea
            className="feature-textarea"
            placeholder="e.g. add input validation and a docstring to every function; or: add a divide method with a ZeroDivisionError check"
            value={featureDescription}
            onChange={(e) => setFeatureDescription(e.target.value)}
          />
          <button className="btn btn-primary" onClick={applyWithAI} disabled={busy || !featureDescription.trim()} style={{ marginTop: 10 }}>
            {busy ? 'Applying…' : 'Apply with AI'}
          </button>
          <p className="muted small" style={{ marginTop: 8 }}>
            Applies to whatever is currently in the code box on the left — including any manual edits you've made.
          </p>
        </div>
      </div>

      {error && <div className="error-box">{error}</div>}
      {busy && <div className="loading-inline"><div className="spinner" /> Working…</div>}

      {result && (
        <>
          <div className="badge-row" style={{ marginTop: 24 }}>
            <span className={`badge ${result.is_syntax_valid ? 'badge-good' : 'badge-bad'}`}>
              Syntax: {result.is_syntax_valid ? 'valid' : 'invalid'}
            </span>
            <span className="badge badge-neutral">Backend: {result.generator_backend}</span>
          </div>

          <div className="tabs">
            {['diff', 'explanation'].map((t) => (
              <div key={t} className={`tab ${view === t ? 'tab-active' : ''}`} onClick={() => setView(t)}>
                {t[0].toUpperCase() + t.slice(1)}
              </div>
            ))}
          </div>

          {view === 'diff' && file && <DiffView before={file.original_source} after={result.refactored_code} />}
          {view === 'explanation' && <div className="summary-box"><p>{result.explanation}</p></div>}
        </>
      )}
    </div>
  )
}
