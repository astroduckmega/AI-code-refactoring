import React from 'react'

/**
 * A plain, dependency-free editable code box. No syntax highlighting —
 * that's a reasonable next step (CodeMirror/Monaco) but out of scope here;
 * this is a real <textarea> the user can type directly into, which is what
 * "modify the code" needs at minimum.
 */
export default function CodeEditor({ value, onChange, language, readOnly = false, minHeight = 320 }) {
  const lineCount = value ? value.split('\n').length : 0

  return (
    <div className="code-editor">
      <div className="code-editor-head">
        <span className="lang-badge">{language}</span>
        {!readOnly && <span className="muted small">Editable buffer</span>}
        <span className="muted small" style={{ marginLeft: 'auto', fontFamily: '"JetBrains Mono", monospace', fontSize: '11.5px' }}>
          {lineCount} {lineCount === 1 ? 'line' : 'lines'}
        </span>
      </div>
      <textarea
        className="code-editor-textarea"
        style={{ minHeight }}
        value={value}
        onChange={(e) => onChange?.(e.target.value)}
        readOnly={readOnly}
        spellCheck={false}
      />
    </div>
  )
}
