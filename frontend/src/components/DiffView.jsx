import React, { useState } from 'react'

function computeDiff(oldStr, newStr) {
  const oldLines = oldStr ? oldStr.split('\n') : []
  const newLines = newStr ? newStr.split('\n') : []
  const m = oldLines.length
  const n = newLines.length

  const dp = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0))
  for (let i = m - 1; i >= 0; i--) {
    for (let j = n - 1; j >= 0; j--) {
      dp[i][j] = oldLines[i] === newLines[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1])
    }
  }

  const splitRows = []
  const unifiedOps = []
  let i = 0, j = 0
  let oldLineNum = 1, newLineNum = 1
  let addedCount = 0, removedCount = 0

  while (i < m || j < n) {
    if (i < m && j < n && oldLines[i] === newLines[j]) {
      splitRows.push({
        left: { type: 'ctx', lineNum: oldLineNum, content: oldLines[i] },
        right: { type: 'ctx', lineNum: newLineNum, content: newLines[j] },
      })
      unifiedOps.push({ type: 'ctx', oldLineNum, newLineNum, content: oldLines[i] })
      oldLineNum++
      newLineNum++
      i++
      j++
    } else {
      const remBatch = []
      const addBatch = []

      while (i < m && (j >= n || dp[i + 1][j] >= dp[i][j + 1]) && (j >= n || oldLines[i] !== newLines[j])) {
        remBatch.push({ type: 'rem', lineNum: oldLineNum++, content: oldLines[i] })
        unifiedOps.push({ type: 'rem', oldLineNum: oldLineNum - 1, newLineNum: null, content: oldLines[i] })
        removedCount++
        i++
      }
      while (j < n && (i >= m || dp[i][j + 1] >= dp[i + 1][j]) && (i >= m || oldLines[i] !== newLines[j])) {
        addBatch.push({ type: 'add', lineNum: newLineNum++, content: newLines[j] })
        unifiedOps.push({ type: 'add', oldLineNum: null, newLineNum: newLineNum - 1, content: newLines[j] })
        addedCount++
        j++
      }

      const maxLen = Math.max(remBatch.length, addBatch.length)
      for (let k = 0; k < maxLen; k++) {
        splitRows.push({
          left: remBatch[k] || { type: 'empty', lineNum: null, content: '' },
          right: addBatch[k] || { type: 'empty', lineNum: null, content: '' },
        })
      }
    }
  }

  return { splitRows, unifiedOps, addedCount, removedCount }
}

export default function DiffView({ before, after }) {
  const [mode, setMode] = useState('split') // 'split' | 'unified'
  const { splitRows, unifiedOps, addedCount, removedCount } = computeDiff(before || '', after || '')

  return (
    <div className="diff-container">
      <div className="diff-toolbar">
        <div className="diff-stats">
          <span className="diff-stat-rem">−{removedCount} lines</span>
          <span className="diff-stat-add">+{addedCount} lines</span>
        </div>
        <div className="diff-mode-toggle">
          <button
            type="button"
            className={`diff-toggle-btn ${mode === 'split' ? 'active' : ''}`}
            onClick={() => setMode('split')}
          >
            Side-by-Side
          </button>
          <button
            type="button"
            className={`diff-toggle-btn ${mode === 'unified' ? 'active' : ''}`}
            onClick={() => setMode('unified')}
          >
            Unified
          </button>
        </div>
      </div>

      {mode === 'split' ? (
        <div className="split-diff-wrapper">
          <div className="split-diff-header">
            <div className="split-pane-header">
              <span className="split-header-badge rem">Original</span>
              <span className="split-header-title">Original Source</span>
            </div>
            <div className="split-pane-header">
              <span className="split-header-badge add">Refactored</span>
              <span className="split-header-title">Refactored Result</span>
            </div>
          </div>
          <div className="split-diff-body">
            {splitRows.map((row, idx) => (
              <div key={idx} className="split-diff-row">
                <div className={`split-cell split-cell-left diff-${row.left.type}`}>
                  <span className="diff-gutter">{row.left.lineNum || ''}</span>
                  <span className="diff-sign">{row.left.type === 'rem' ? '−' : ''}</span>
                  <span className="diff-code">{row.left.content || '\u00A0'}</span>
                </div>
                <div className={`split-cell split-cell-right diff-${row.right.type}`}>
                  <span className="diff-gutter">{row.right.lineNum || ''}</span>
                  <span className="diff-sign">{row.right.type === 'add' ? '+' : ''}</span>
                  <span className="diff-code">{row.right.content || '\u00A0'}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="diff-view">
          {unifiedOps.map((op, idx) => (
            <div key={idx} className={`diff-line diff-${op.type}`}>
              <span className="diff-gutter">{op.type === 'add' ? '+' : op.type === 'rem' ? '−' : '\u00A0'}</span>
              <span className="diff-content">{op.content || '\u00A0'}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
