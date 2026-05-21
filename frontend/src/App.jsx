import Header from './components/Header.jsx'
import UploadZone from './components/UploadZone.jsx'
import DiagramPreview from './components/DiagramPreview.jsx'
import ResultsPanel from './components/ResultsPanel.jsx'
import { useEvaluation } from './hooks/useEvaluation.js'

/**
 * DiagramIQ — Main application.
 *
 * Single-page layout: Upload → Processing → Results
 */
export default function App() {
  const {
    state,
    file,
    preview,
    uploadProgress,
    result,
    error,
    jobId,
    jobMessage,
    selectFile,
    evaluate,
    reset,
  } = useEvaluation()

  const isProcessing = state === 'uploading' || state === 'processing'

  return (
    <div className="min-h-screen flex flex-col" style={{ background: 'var(--bg-primary)' }}>
      <Header />

      <main className="flex-1 px-4 py-6 mx-auto w-full" style={{ maxWidth: '900px' }}>
        {/* Pipeline status bar */}
        {isProcessing && (
          <div
            className="mb-4 p-3 flex items-center gap-3 animate-fade-in"
            style={{
              background: 'var(--bg-card)',
              borderRadius: 'var(--radius)',
              border: '1px solid var(--accent-blue-dim)',
            }}
          >
            <div className="spinner" />
            <div className="flex-1">
              <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                {state === 'uploading'
                ? 'Uploading image...'
                : jobMessage || 'Waiting for background evaluation...'}
              </p>
              <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
                {state === 'uploading'
                  ? `${uploadProgress}% uploaded`
                  : jobId
                    ? `Job ID: ${jobId}. Polling for results...`
                    : 'OCR → Detection → Parsing → Scoring (this may take a moment)'}
              </p>
            </div>
            {state === 'uploading' && (
              <div
                className="h-1 rounded-full overflow-hidden"
                style={{ width: '80px', background: 'var(--bg-tertiary)' }}
              >
                <div
                  className="h-full rounded-full transition-all duration-300"
                  style={{ width: `${uploadProgress}%`, background: 'var(--accent-blue)' }}
                />
              </div>
            )}
          </div>
        )}

        {/* Error banner */}
        {error && (
          <div
            className="mb-4 p-3 flex items-center gap-3 animate-fade-in"
            style={{
              background: 'rgba(239,68,68,0.1)',
              borderRadius: 'var(--radius)',
              border: '1px solid rgba(239,68,68,0.3)',
            }}
          >
            <span style={{ color: 'var(--accent-red)', fontSize: '18px' }}>⚠</span>
            <div className="flex-1">
              <p className="text-sm" style={{ color: 'var(--accent-red)' }}>
                Evaluation failed
              </p>
              <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
                {error}
              </p>
            </div>
            <button
              onClick={reset}
              className="text-xs px-3 py-1 rounded cursor-pointer"
              style={{
                color: 'var(--text-secondary)',
                background: 'var(--bg-tertiary)',
                border: 'none',
              }}
            >
              Try Again
            </button>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
          {/* Left column: Upload */}
          <div className="lg:col-span-2 flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
                Input
              </h2>
              {file && (
                <button
                  onClick={reset}
                  className="text-xs px-2 py-1 rounded cursor-pointer"
                  style={{
                    color: 'var(--text-muted)',
                    background: 'var(--bg-tertiary)',
                    border: 'none',
                  }}
                >
                  Clear
                </button>
              )}
            </div>

            {!file ? (
              <UploadZone onFileSelect={selectFile} disabled={isProcessing} />
            ) : (
              <>
                <DiagramPreview preview={preview} file={file} onRemove={reset} />
                {state === 'idle' && (
                  <button
                    id="evaluate-button"
                    onClick={evaluate}
                    className="w-full py-3 rounded-lg text-sm font-semibold cursor-pointer transition-all duration-200"
                    style={{
                      background: 'var(--accent-blue)',
                      color: '#fff',
                      border: 'none',
                      letterSpacing: '0.02em',
                    }}
                    onMouseEnter={(e) => e.target.style.background = '#2563eb'}
                    onMouseLeave={(e) => e.target.style.background = 'var(--accent-blue)'}
                  >
                    Evaluate Diagram
                  </button>
                )}
              </>
            )}

            {/* Info panel */}
            <div
              className="p-3"
              style={{
                background: 'var(--bg-card)',
                borderRadius: 'var(--radius)',
                border: '1px solid var(--border)',
              }}
            >
              <h3 className="text-xs font-semibold uppercase tracking-wider mb-2"
                style={{ color: 'var(--text-muted)' }}>
                Supported
              </h3>
              <ul className="flex flex-col gap-1 text-xs" style={{ color: 'var(--text-secondary)' }}>
                <li>✦ Human heart diagrams</li>
                <li>✦ Handwritten or printed labels</li>
                <li>✦ Blood flow arrows</li>
                <li>✦ Partial marking supported</li>
              </ul>
            </div>
          </div>

          {/* Right column: Results */}
          <div className="lg:col-span-3">
            <h2 className="text-sm font-semibold mb-4" style={{ color: 'var(--text-primary)' }}>
              Evaluation Results
            </h2>

            {result ? (
              <ResultsPanel result={result} />
            ) : (
              <div
                className="flex flex-col items-center justify-center py-16"
                style={{
                  background: 'var(--bg-card)',
                  borderRadius: 'var(--radius-lg)',
                  border: '1px solid var(--border)',
                }}
              >
                <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                  strokeWidth="1" style={{ color: 'var(--border-accent)', marginBottom: '12px' }}>
                  <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                  <polyline points="14 2 14 8 20 8" />
                  <line x1="16" y1="13" x2="8" y2="13" />
                  <line x1="16" y1="17" x2="8" y2="17" />
                  <polyline points="10 9 9 9 8 9" />
                </svg>
                <p className="text-sm" style={{ color: 'var(--text-muted)' }}>
                  Upload a diagram to see evaluation results
                </p>
              </div>
            )}
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer
        className="border-t px-6 py-3 flex items-center justify-between text-xs"
        style={{ borderColor: 'var(--border)', color: 'var(--text-muted)' }}
      >
        <span>DiagramIQ v0.1.0 — Research MVP</span>
        <span>Pipeline: PaddleOCR + YOLOv8 + OpenCV + Qwen2.5-VL</span>
      </footer>
    </div>
  )
}
