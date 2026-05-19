/**
 * Detailed score breakdown table.
 */
export default function ScoreBreakdown({ breakdown = [], structuralChecks = [] }) {
  if (!breakdown.length) return null

  // Separate labels, connections, and structure
  const labels = breakdown.filter((b) => !b.component.startsWith('Flow:') && !b.component.startsWith('Structure:'))
  const flows = breakdown.filter((b) => b.component.startsWith('Flow:'))
  const structures = breakdown.filter((b) => b.component.startsWith('Structure:'))

  const renderRow = (item, idx) => {
    const statusClass = `badge badge-${item.status}`
    return (
      <tr key={idx} style={{ borderBottom: '1px solid var(--border)' }}>
        <td className="py-2 px-3 text-sm" style={{ color: 'var(--text-primary)' }}>
          {item.component}
        </td>
        <td className="py-2 px-3 text-center">
          <span className={statusClass}>{item.status}</span>
        </td>
        <td className="py-2 px-3 text-center font-mono text-sm" style={{ color: 'var(--text-secondary)' }}>
          {item.earned}/{item.weight}
        </td>
        <td className="py-2 px-3 text-xs" style={{ color: 'var(--text-muted)' }}>
          {item.note}
        </td>
      </tr>
    )
  }

  const renderSection = (title, items) => {
    if (!items.length) return null
    return (
      <>
        <tr>
          <td
            colSpan={4}
            className="py-2 px-3 text-xs font-semibold uppercase tracking-wider"
            style={{ color: 'var(--accent-blue)', background: 'var(--bg-tertiary)' }}
          >
            {title}
          </td>
        </tr>
        {items.map(renderRow)}
      </>
    )
  }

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
      <div className="px-4 py-3" style={{ borderBottom: '1px solid var(--border)' }}>
        <h3 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
          Score Breakdown
        </h3>
      </div>

      <div style={{ overflowX: 'auto' }}>
        <table className="w-full text-left" style={{ minWidth: '500px' }}>
          <thead>
            <tr style={{ borderBottom: '1px solid var(--border)' }}>
              <th className="py-2 px-3 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>
                Component
              </th>
              <th className="py-2 px-3 text-xs font-medium text-center" style={{ color: 'var(--text-muted)' }}>
                Status
              </th>
              <th className="py-2 px-3 text-xs font-medium text-center" style={{ color: 'var(--text-muted)' }}>
                Points
              </th>
              <th className="py-2 px-3 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>
                Note
              </th>
            </tr>
          </thead>
          <tbody>
            {renderSection('Labels', labels)}
            {renderSection('Blood Flow', flows)}
            {renderSection('Structure', structures)}
          </tbody>
        </table>
      </div>
    </div>
  )
}
