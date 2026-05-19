import ScoreBreakdown from './ScoreBreakdown.jsx'

/**
 * Results panel displaying score, detected labels, feedback, and breakdown.
 */
export default function ResultsPanel({ result }) {
  if (!result) return null

  const {
    score = 0,
    max_score = 0,
    percentage = 0,
    grade = '',
    accuracy = '',
    evaluation_summary = null,
    detected_labels = [],
    missing_labels = [],
    incorrect_labels = [],
    feedback = [],
    score_breakdown = [],
    structural_checks = [],
  } = result

  // Score ring color
  const ringColor =
    percentage >= 75 ? 'var(--accent-green)' :
    percentage >= 50 ? 'var(--accent-amber)' :
    'var(--accent-red)'

  // SVG circle props for score ring
  const radius = 40
  const circumference = 2 * Math.PI * radius
  const dashOffset = circumference - (percentage / 100) * circumference

  return (
    <div className="flex flex-col gap-4 animate-fade-in">
      {/* Score Card */}
      <div
        className="flex items-center gap-6 p-5"
        style={{
          background: 'var(--bg-card)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border)',
        }}
      >
        {/* Score Ring */}
        <div className="relative flex-shrink-0">
          <svg width="96" height="96" viewBox="0 0 96 96">
            <circle
              cx="48" cy="48" r={radius}
              fill="none" stroke="var(--bg-tertiary)" strokeWidth="6"
            />
            <circle
              cx="48" cy="48" r={radius}
              fill="none" stroke={ringColor} strokeWidth="6"
              strokeLinecap="round"
              strokeDasharray={circumference}
              strokeDashoffset={dashOffset}
              transform="rotate(-90 48 48)"
              style={{ transition: 'stroke-dashoffset 1s ease-out' }}
            />
          </svg>
          <div
            className="absolute inset-0 flex flex-col items-center justify-center"
          >
            <span className="text-lg font-bold font-mono" style={{ color: ringColor }}>
              {score}
            </span>
            <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
              / {max_score}
            </span>
          </div>
        </div>

        {/* Grade + Summary */}
        <div className="flex-1">
          <div className="flex items-center gap-2 mb-1">
            <span
              className="text-lg font-bold"
              style={{ color: ringColor }}
            >
              {grade}
            </span>
            <span className="text-sm font-mono" style={{ color: 'var(--text-secondary)' }}>
              {percentage}%
            </span>
          </div>
          <div className="flex gap-4 text-xs" style={{ color: 'var(--text-muted)' }}>
            <span className="status-correct">● {detected_labels.length} detected</span>
            <span className="status-missing">● {missing_labels.length} missing</span>
            <span className="status-incorrect">● {incorrect_labels.length} incorrect</span>
          </div>
        </div>
      </div>

      {/* Labels */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Detected Labels */}
        <div
          className="p-4"
          style={{
            background: 'var(--bg-card)',
            borderRadius: 'var(--radius-lg)',
            border: '1px solid var(--border)',
          }}
        >
          <h3 className="text-xs font-semibold uppercase tracking-wider mb-3"
            style={{ color: 'var(--text-muted)' }}>
            Detected Labels
          </h3>
          <div className="flex flex-wrap gap-2">
            {detected_labels.length > 0 ? detected_labels.map((label, i) => (
              <span key={i} className="badge badge-correct">{label}</span>
            )) : (
              <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
                No labels detected
              </span>
            )}
          </div>
        </div>

        {/* Missing Labels */}
        <div
          className="p-4"
          style={{
            background: 'var(--bg-card)',
            borderRadius: 'var(--radius-lg)',
            border: '1px solid var(--border)',
          }}
        >
          <h3 className="text-xs font-semibold uppercase tracking-wider mb-3"
            style={{ color: 'var(--text-muted)' }}>
            Missing Labels
          </h3>
          <div className="flex flex-wrap gap-2">
            {missing_labels.length > 0 ? missing_labels.map((label, i) => (
              <span key={i} className="badge badge-missing">{label}</span>
            )) : (
              <span className="text-xs" style={{ color: 'var(--accent-green)' }}>
                All required labels found!
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Incorrect Labels */}
      {incorrect_labels.length > 0 && (
        <div
          className="p-4"
          style={{
            background: 'var(--bg-card)',
            borderRadius: 'var(--radius-lg)',
            border: '1px solid var(--border)',
          }}
        >
          <h3 className="text-xs font-semibold uppercase tracking-wider mb-3"
            style={{ color: 'var(--text-muted)' }}>
            Labeling Errors
          </h3>
          {incorrect_labels.map((err, i) => (
            <div key={i} className="flex items-center gap-2 mb-2 text-sm">
              <span className="badge badge-incorrect">{err.predicted}</span>
              <span style={{ color: 'var(--text-muted)' }}>→</span>
              <span className="badge badge-correct">{err.actual}</span>
              {err.details && (
                <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
                  — {err.details}
                </span>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Feedback */}
      <div
        className="p-4"
        style={{
          background: 'var(--bg-card)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border)',
        }}
      >
        <h3 className="text-xs font-semibold uppercase tracking-wider mb-3"
          style={{ color: 'var(--text-muted)' }}>
          Feedback
        </h3>
        <ul className="flex flex-col gap-2">
          {feedback.map((msg, i) => (
            <li key={i} className="text-sm flex gap-2" style={{ color: 'var(--text-secondary)' }}>
              <span style={{ color: 'var(--accent-blue)', flexShrink: 0 }}>›</span>
              {msg}
            </li>
          ))}
        </ul>
      </div>

      {evaluation_summary && (
        <div
          className="p-4"
          style={{
            background: 'var(--bg-card)',
            borderRadius: 'var(--radius-lg)',
            border: '1px solid var(--border)',
          }}
        >
          <h3 className="text-xs font-semibold uppercase tracking-wider mb-3"
            style={{ color: 'var(--text-muted)' }}>
            Diagram Evaluation Snapshot
          </h3>
          <div className="grid gap-2 text-sm" style={{ color: 'var(--text-secondary)' }}>
            <div><strong>Accuracy:</strong> {accuracy}</div>
            <div><strong>Structure:</strong> {evaluation_summary.diagram_structure}</div>
            <div><strong>Labeling:</strong> {evaluation_summary.labeling}</div>
            <div><strong>Neatness:</strong> {evaluation_summary.neatness}</div>
            <div><strong>Cleanliness:</strong> {evaluation_summary.cleanliness}</div>
            <div><strong>Proportions:</strong> {evaluation_summary.proportions}</div>
          </div>
        </div>
      )}

      {/* Score Breakdown Table */}
      <ScoreBreakdown breakdown={score_breakdown} structuralChecks={structural_checks} />
    </div>
  )
}
