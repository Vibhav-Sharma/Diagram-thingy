import { useCallback, useRef, useState } from 'react'

/**
 * Drag-and-drop upload zone with file type validation.
 */
export default function UploadZone({ onFileSelect, disabled = false }) {
  const [isDragOver, setIsDragOver] = useState(false)
  const inputRef = useRef(null)

  const ACCEPTED = ['image/jpeg', 'image/png', 'image/webp', 'image/bmp', 'image/tiff']

  const handleDrop = useCallback((e) => {
    e.preventDefault()
    setIsDragOver(false)
    if (disabled) return

    const file = e.dataTransfer.files?.[0]
    if (file && ACCEPTED.includes(file.type)) {
      onFileSelect(file)
    }
  }, [onFileSelect, disabled])

  const handleDragOver = useCallback((e) => {
    e.preventDefault()
    if (!disabled) setIsDragOver(true)
  }, [disabled])

  const handleDragLeave = useCallback(() => {
    setIsDragOver(false)
  }, [])

  const handleClick = useCallback(() => {
    if (!disabled) inputRef.current?.click()
  }, [disabled])

  const handleChange = useCallback((e) => {
    const file = e.target.files?.[0]
    if (file) onFileSelect(file)
  }, [onFileSelect])

  return (
    <div
      id="upload-zone"
      onClick={handleClick}
      onDrop={handleDrop}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      className="relative cursor-pointer transition-all duration-200"
      style={{
        border: `2px dashed ${isDragOver ? 'var(--accent-blue)' : 'var(--border-accent)'}`,
        borderRadius: 'var(--radius-lg)',
        padding: '40px 24px',
        textAlign: 'center',
        background: isDragOver ? 'rgba(59,130,246,0.05)' : 'var(--bg-card)',
        opacity: disabled ? 0.5 : 1,
        pointerEvents: disabled ? 'none' : 'auto',
      }}
    >
      <input
        ref={inputRef}
        type="file"
        accept={ACCEPTED.join(',')}
        onChange={handleChange}
        className="hidden"
      />

      {/* Upload icon */}
      <div
        className="mx-auto mb-3 w-12 h-12 rounded-full flex items-center justify-center"
        style={{ background: 'var(--bg-tertiary)' }}
      >
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
          style={{ color: 'var(--accent-blue)' }}
        >
          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
          <polyline points="17 8 12 3 7 8" />
          <line x1="12" y1="3" x2="12" y2="15" />
        </svg>
      </div>

      <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
        Drop your heart diagram here
      </p>
      <p className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>
        or click to browse — JPEG, PNG, WebP (max 10MB)
      </p>
    </div>
  )
}
