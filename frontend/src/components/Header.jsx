/**
 * Application header with system status indicator.
 */
export default function Header() {
  return (
    <header
      className="border-b flex items-center justify-between px-6 py-4"
      style={{ borderColor: 'var(--border)', background: 'var(--bg-secondary)' }}
    >
      <div className="flex items-center gap-3">
        {/* Logo mark */}
        <div
          className="w-8 h-8 rounded-lg flex items-center justify-center text-sm font-bold"
          style={{ background: 'linear-gradient(135deg, var(--accent-blue), var(--accent-purple))' }}
        >
          DQ
        </div>
        <div>
          <h1 className="text-base font-semibold" style={{ color: 'var(--text-primary)' }}>
            DiagramIQ
          </h1>
          <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
            Heart Diagram Evaluation System
          </p>
        </div>
      </div>
      <div className="flex items-center gap-2">
        <span
          className="inline-block w-2 h-2 rounded-full"
          style={{ background: 'var(--accent-green)' }}
        />
        <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
          System Active
        </span>
      </div>
    </header>
  )
}
