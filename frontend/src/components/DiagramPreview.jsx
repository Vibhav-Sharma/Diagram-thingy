/**
 * Uploaded diagram image preview with file info.
 */
export default function DiagramPreview({ preview, file, onRemove }) {
  if (!preview) return null

  return (
    <div
      className="animate-fade-in"
      style={{
        background: 'var(--bg-card)',
        borderRadius: 'var(--radius-lg)',
        border: '1px solid var(--border)',
        overflow: 'hidden',
      }}
    >
      {/* Image */}
      <div
        className="relative"
        style={{ background: '#000', maxHeight: '300px', overflow: 'hidden' }}
      >
        <img
          src={preview}
          alt="Uploaded diagram"
          className="w-full object-contain"
          style={{ maxHeight: '300px' }}
        />
      </div>

      {/* File info bar */}
      <div
        className="flex items-center justify-between px-4 py-2"
        style={{ borderTop: '1px solid var(--border)' }}
      >
        <div className="flex items-center gap-2">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor"
            strokeWidth="2" style={{ color: 'var(--text-muted)' }}>
            <rect x="3" y="3" width="18" height="18" rx="2" />
            <circle cx="8.5" cy="8.5" r="1.5" />
            <polyline points="21 15 16 10 5 21" />
          </svg>
          <span className="text-xs font-mono" style={{ color: 'var(--text-secondary)' }}>
            {file?.name}
          </span>
          <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
            ({(file?.size / 1024).toFixed(1)} KB)
          </span>
        </div>
        {onRemove && (
          <button
            onClick={onRemove}
            className="text-xs px-2 py-1 rounded cursor-pointer transition-colors"
            style={{
              color: 'var(--text-muted)',
              background: 'var(--bg-tertiary)',
              border: 'none',
            }}
            onMouseEnter={(e) => e.target.style.color = 'var(--accent-red)'}
            onMouseLeave={(e) => e.target.style.color = 'var(--text-muted)'}
          >
            Remove
          </button>
        )}
      </div>
    </div>
  )
}
