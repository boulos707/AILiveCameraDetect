import { useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  Camera,
  CheckCircle2,
  Clock3,
  Hand,
  HardHat,
  ImageUp,
  LayoutDashboard,
  MapPin,
  Menu,
  Play,
  Settings,
  ShieldCheck,
  Square,
  Users,
  Wind,
  X,
} from 'lucide-react'
import { checkImage, getCameraStatus, startCamera, stopCamera } from './api/camera'
import {
  clearAuthToken,
  downloadReport,
  generateReport,
  getAuthToken,
  getCurrentUser,
  getMonitoringStats,
  getReports,
  getViolationEvidence,
  getViolationHistory,
  login,
  logout,
  setAuthToken,
} from './api/laravel'
import { CAMERA_STREAM_URL } from './config'

const navItems = [
  { label: 'Live Monitoring', icon: Camera, page: 'monitoring' },
  { label: 'Image Check', icon: ImageUp, page: 'image-check' },
  { label: 'Reports', icon: BarChart3, page: 'reports' },
]

const VIOLATION_META = {
  'NO-Mask': { title: 'Missing Masks', icon: Wind, severity: 'High' },
  'NO-Gloves': { title: 'Missing Gloves', icon: Hand, severity: 'High' },
  'NO-Hairnet': { title: 'Missing Hairnets', icon: HardHat, severity: 'Medium' },
}

const FALLBACK_META = {
  title: 'PPE Violation',
  icon: AlertTriangle,
  severity: 'Medium',
}

function metaFor(type) {
  return VIOLATION_META[type] || FALLBACK_META
}

function formatTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

function formatDateTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function initials(name) {
  return (name || 'SM')
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() || '')
    .join('')
}

function Sidebar({ isOpen, onClose, user, onLogin, onLogout, authBusy, authError, activePage, onNavigate }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  function handleSubmit(event) {
    event.preventDefault()
    onLogin({ email, password })
    setPassword('')
  }

  return (
    <>
      {isOpen && <div className="sidebar-backdrop" onClick={onClose} aria-hidden="true" />}
      <aside className={`sidebar ${isOpen ? 'sidebar--open' : ''}`}>
        <div className="sidebar__brand">
          <div className="brand-mark">
            <ShieldCheck size={22} strokeWidth={2.2} />
          </div>
          <div>
            <div className="brand-name">SafeKitchen</div>
            <div className="brand-subtitle">Safety Monitoring</div>
          </div>
          <button className="sidebar__close" onClick={onClose} aria-label="Close navigation">
            <X size={20} />
          </button>
        </div>

        <nav className="sidebar__nav" aria-label="Main navigation">
          <p className="nav-label">MENU</p>
          {navItems.map(({ label, icon: Icon, page }) => {
            const active = activePage === page
            return (
              <button
                key={label}
                type="button"
                className={`nav-item ${active ? 'nav-item--active' : ''}`}
                aria-current={active ? 'page' : undefined}
                onClick={() => { onNavigate(page); onClose(); }}
              >
                <Icon size={19} strokeWidth={1.9} />
                <span>{label}</span>
                {active && <span className="nav-item__dot" />}
              </button>
            )
          })}
        </nav>

        <div className="sidebar__footer">
          <div className="system-card">
            <div className="system-card__icon">
              <Activity size={17} />
            </div>
            <div>
              <p className="system-card__title">System Status</p>
              <p className="system-card__text">
                {user ? 'Backend connected' : 'Backend not connected'}
              </p>
            </div>
          </div>

          {user ? (
            <div className="user-card">
              <div className="avatar">{initials(user.name)}</div>
              <div className="user-card__info">
                <p className="user-card__name">{user.name}</p>
                <p className="user-card__role">Safety Manager</p>
              </div>
              <button
                type="button"
                className="user-card__logout"
                onClick={onLogout}
                aria-label="Disconnect from backend"
              >
                <X size={15} />
              </button>
            </div>
          ) : (
            <form className="auth-card" onSubmit={handleSubmit}>
              <p className="auth-card__title">Connect to backend</p>
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="Email"
                autoComplete="username"
                required
              />
              <input
                type="password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder="Password"
                autoComplete="current-password"
                required
              />
              <button type="submit" className="btn btn--connect" disabled={authBusy}>
                {authBusy ? 'Connecting…' : 'Sign in'}
              </button>
              {authError && <p className="auth-error" role="alert">{authError}</p>}
            </form>
          )}
        </div>
      </aside>
    </>
  )
}

function StatCard({ label, value, note, icon: Icon, tone }) {
  return (
    <article className="stat-card">
      <div className={`stat-card__icon stat-card__icon--${tone}`}>
        <Icon size={22} strokeWidth={2} />
      </div>
      <div className="stat-card__content">
        <p className="stat-card__label">{label}</p>
        <p className="stat-card__value">{value}</p>
        <p className="stat-card__note">{note}</p>
      </div>
    </article>
  )
}

function CameraFeed({ isMonitoring, time, streamKey, onStreamError, resolution }) {
  return (
    <section className="panel camera-panel">
      <header className="panel-header">
        <div className="panel-header__title">
          <h2>Camera Feed</h2>
          <p>Main kitchen area</p>
        </div>
        <div className="camera-select">
          <span className="camera-select__dot" />
          CAM 01
        </div>
      </header>

      <div className={`camera-feed ${isMonitoring ? 'camera-feed--live' : ''}`}>
        <div className="camera-feed__grid" />

        {isMonitoring && (
          <img
            key={streamKey}
            className="camera-feed__video"
            src={`${CAMERA_STREAM_URL}?session=${streamKey}`}
            alt="Live webcam feed"
            onError={onStreamError}
          />
        )}

        <div className={`feed-badge ${isMonitoring ? 'feed-badge--live' : ''}`}>
          <span className="feed-badge__dot" />
          {isMonitoring ? 'LIVE' : 'STANDBY'}
        </div>
        <div className="camera-feed__time">{time}</div>

        {!isMonitoring && (
          <div className="camera-feed__center">
            <div className="camera-icon-ring">
              <Camera size={34} strokeWidth={1.6} />
            </div>
            <h3>Camera Preview</h3>
            <p>Start monitoring to show the live webcam feed here.</p>
            <span className="preview-tag">CAMERA CONNECTED · STREAM READY</span>
          </div>
        )}

        {isMonitoring && <div className="scan-line" aria-hidden="true" />}

        <div className="camera-feed__footer">
          <div className="feed-location">
            <MapPin size={15} />
            <span>Kitchen Main · Zone A</span>
          </div>
          <span className="feed-resolution">
            {resolution?.width && resolution?.height
              ? `${resolution.width} × ${resolution.height}`
              : '640 × 480'}
          </span>
        </div>
      </div>
    </section>
  )
}

function MonitoringControls({ isMonitoring, isBusy, error, onStart, onStop }) {
  return (
    <section className="panel controls-panel">
      <header className="panel-header">
        <div className="panel-header__title">
          <h2>Monitoring Controls</h2>
          <p>Manage the camera session</p>
        </div>
      </header>

      <div className="controls-body">
        <div className="control-status">
          <div className={`control-status__indicator ${isMonitoring ? 'control-status__indicator--live' : ''}`}>
            <span />
          </div>
          <div>
            <p className="control-status__title">
              {isMonitoring ? 'Camera is streaming' : 'Camera is stopped'}
            </p>
            <p className="control-status__text">
              {isMonitoring
                ? 'Webcam feed is live. Confirmed PPE violations are sent to the backend.'
                : 'Start the camera to show the live feed on the dashboard.'}
            </p>
          </div>
        </div>

        {error && <p className="camera-error" role="alert">{error}</p>}

        <div className="control-buttons">
          <button
            type="button"
            className="btn btn--start"
            onClick={onStart}
            disabled={isBusy || isMonitoring}
          >
            <Play size={18} fill="currentColor" />
            Start Monitoring
          </button>
          <button
            type="button"
            className="btn btn--stop"
            onClick={onStop}
            disabled={isBusy || !isMonitoring}
          >
            <Square size={16} fill="currentColor" />
            Stop Monitoring
          </button>
        </div>

        <p className="controls-note">
          Evidence snapshots and violation events are stored in PostgreSQL by Laravel.
        </p>
      </div>
    </section>
  )
}

function CurrentViolations({ violations, total, error, onViewHistory }) {
  const items = violations.slice(0, 3)

  return (
    <section className="panel violations-panel">
      <header className="panel-header">
        <div className="panel-header__title">
          <h2>Current Violations</h2>
          <p>Latest confirmed PPE events</p>
        </div>
        <span className="count-badge">{total}</span>
      </header>

      {error && <p className="data-error" role="alert">{error}</p>}

      <div className="violation-list">
        {items.length === 0 && !error && (
          <p className="empty-state">No violation events recorded yet.</p>
        )}

        {items.map((item) => {
          const { title, icon: Icon, severity } = metaFor(item.violation_type)
          return (
            <article className="violation-item" key={item.id}>
              <div className={`violation-icon violation-icon--${severity.toLowerCase()}`}>
                <Icon size={19} strokeWidth={2} />
              </div>
              <div className="violation-info">
                <div className="violation-info__top">
                  <h3>{title}</h3>
                  <span className={`severity severity--${severity.toLowerCase()}`}>{severity}</span>
                </div>
                <p className="violation-meta">
                  {item.temporary_worker_id} <span>·</span> {item.camera_location || 'Kitchen'}
                </p>
                <p className="violation-time">
                  <Clock3 size={13} /> {formatDateTime(item.occurred_at)}
                  <span className="confidence-tag">{Math.round(Number(item.confidence) * 100)}%</span>
                </p>
              </div>
            </article>
          )
        })}
      </div>

      <button type="button" className="view-all" onClick={onViewHistory}>
        View violation history <span aria-hidden="true">→</span>
      </button>
    </section>
  )
}

function ViolationHistory({ rows, total, currentPage, lastPage, loading, error, filters, onFilter, onLoadMore, onViewEvidence }) {
  return (
    <section className="panel history-panel" id="violation-history">
      <header className="panel-header">
        <div className="panel-header__title">
          <h2>Violation History</h2>
          <p>{total} events stored in PostgreSQL</p>
        </div>
        <span className="count-badge">{rows.length}</span>
      </header>

      <div className="history-filters">
        <select
          value={filters.violation_type}
          onChange={(event) => onFilter('violation_type', event.target.value)}
          aria-label="Filter by violation type"
        >
          <option value="">All violation types</option>
          <option value="NO-Mask">NO-Mask</option>
          <option value="NO-Gloves">NO-Gloves</option>
          <option value="NO-Hairnet">NO-Hairnet</option>
        </select>
        <input
          type="date"
          value={filters.from}
          onChange={(event) => onFilter('from', event.target.value)}
          aria-label="From date"
        />
        <input
          type="date"
          value={filters.to}
          onChange={(event) => onFilter('to', event.target.value)}
          aria-label="To date"
        />
      </div>

      {error && <p className="data-error" role="alert">{error}</p>}

      <div className="history-list">
        {rows.length === 0 && !loading && !error && (
          <p className="empty-state">No events match these filters.</p>
        )}

        {rows.map((item) => {
          const { title, icon: Icon } = metaFor(item.violation_type)
          return (
            <article className="history-row" key={item.id}>
              <div className="history-row__type">
                <Icon size={16} />
                <span>{title}</span>
              </div>
              <div className="history-row__worker">{item.temporary_worker_id}</div>
              <div className="history-row__camera">
                <MapPin size={13} />
                {item.camera_location || item.camera_name || '—'}
              </div>
              <div className="history-row__time">{formatDateTime(item.occurred_at)}</div>
              <div className="history-row__confidence">
                {Math.round(Number(item.confidence) * 100)}%
              </div>
              <div className="history-row__evidence">
                {item.evidence_path || item.evidence_url ? (
                  <button
                    type="button"
                    className="evidence-link"
                    onClick={() => onViewEvidence(item)}
                  >
                    Evidence
                  </button>
                ) : (
                  <span>—</span>
                )}
              </div>
            </article>
          )
        })}
      </div>

      {currentPage < lastPage && (
        <button type="button" className="view-all" onClick={onLoadMore} disabled={loading}>
          {loading ? 'Loading…' : 'Load more'}
        </button>
      )}
    </section>
  )
}



function ReportsPage({ reports, loading, error, onGenerate, generating, onDownload }) {
  const rows = reports.data || []
  return (
    <div className="page-content">
      <div className="page-intro">
        <div>
          <h2>Safety Reports</h2>
          <p>Automatic 2-hour PPE compliance reports. Counts use stored violation events (deduped by event key), so repeated frames are not double-counted.</p>
        </div>
        <button type="button" className="btn btn--start" onClick={onGenerate} disabled={generating || !onGenerate}>
          {generating ? 'Generating...' : 'Generate report now'}
        </button>
      </div>
      {!onGenerate && <p className="empty-state">Sign in from the sidebar to load and generate reports.</p>}
      {error && <p className="data-error" role="alert">{error}</p>}
      <section className="panel history-panel">
        <header className="panel-header">
          <div className="panel-header__title">
            <h2>Report History</h2>
            <p>{reports.total || 0} reports saved in PostgreSQL</p>
          </div>
          <span className="count-badge">{rows.length}</span>
        </header>
        <div className="history-list">
          {rows.length === 0 && !loading && !error && (
            <p className="empty-state">No reports yet. The scheduler generates one every 2 hours (or generate one now).</p>
          )}
          {rows.map((report) => (
            <article className="history-row report-row" key={report.id}>
              <div className="history-row__type"><BarChart3 size={16} /><span>{report.name}</span></div>
              <div className="history-row__worker">{report.unique_workers_detected} workers</div>
              <div className="history-row__camera">{report.total_violation_events} violations</div>
              <div className="history-row__time">{formatDateTime(report.period_start)} - {formatTime(report.period_end)}</div>
              <div className="history-row__confidence">{Number(report.overall_compliance_percent).toFixed(1)}%</div>
              <div className="history-row__evidence">
                <button type="button" className="evidence-link" onClick={() => onDownload(report)}>Download PDF</button>
              </div>
            </article>
          ))}
        </div>
        {rows[0] && (
          <div className="report-legend">
            <span>Latest: Gloves missing {rows[0].missing_gloves_count}</span>
            <span>Masks missing {rows[0].missing_masks_count}</span>
            <span>Hairnets missing {rows[0].missing_hairnets_count}</span>
            <span>Gloves {Number(rows[0].gloves_compliance_percent).toFixed(1)}%</span>
            <span>Masks {Number(rows[0].masks_compliance_percent).toFixed(1)}%</span>
            <span>Hairnets {Number(rows[0].hairnets_compliance_percent).toFixed(1)}%</span>
          </div>
        )}
      </section>
    </div>
  )
}
function ImageCheckPage({ user, fileName, result, loading, error, onFile, onReset }) {
  const detections = result?.detections || []
  const violations = result?.violations || []
  const missingPpe = result?.missing_ppe || []

  return (
    <div className="page-content">
      <div className="page-intro">
        <div>
          <h2>Image PPE Check</h2>
          <p>Upload a JPEG or PNG photo to check it with the same PPE models. Results are shown here only; they never enter live monitoring or reports.</p>
        </div>
        <button
          type="button"
          className="btn btn--stop"
          onClick={onReset}
          disabled={!fileName && !result && !error}
        >
          Clear
        </button>
      </div>

      <section className="panel upload-panel">
        <header className="panel-header">
          <div className="panel-header__title">
            <h2>Upload Image</h2>
            <p>JPEG or PNG · up to 10 MB · maximum 4096 px</p>
          </div>
        </header>

        <div className="upload-body">
          {!user && (
            <p className="data-error" role="alert">Sign in from the sidebar to check an image.</p>
          )}

          <label
            className={`upload-zone ${loading ? 'upload-zone--busy' : ''}`}
            onDragOver={(event) => event.preventDefault()}
            onDrop={(event) => {
              event.preventDefault()
              if (user && !loading) onFile(event.dataTransfer.files?.[0])
            }}
          >
            <input
              type="file"
              accept="image/jpeg,image/png"
              disabled={!user || loading}
              onChange={(event) => onFile(event.target.files?.[0])}
            />
            <div className="upload-zone__icon"><ImageUp size={30} strokeWidth={1.7} /></div>
            <h3>{fileName || 'Choose an image or drop it here'}</h3>
            <p>Your photo is checked in memory and is not uploaded to the database.</p>
            <span className="preview-tag">{loading ? 'CHECKING IMAGE…' : 'READY TO CHECK'}</span>
          </label>

          {error && <p className="data-error" role="alert">{error}</p>}
        </div>
      </section>

      {result && (
        <div className="image-result-grid">
          <section className="panel result-image-panel">
            <header className="panel-header">
              <div className="panel-header__title">
                <h2>Annotated Image</h2>
                <p>{result.image_size?.width} × {result.image_size?.height} px</p>
              </div>
              <span className="count-badge">{violations.length}</span>
            </header>
            <div className="result-image-wrap">
              <img className="result-image" src={result.annotated_image} alt="Annotated PPE check result" />
            </div>
            <div className="result-image-legend">
              <span><i className="legend-dot legend-dot--present" /> Detected PPE</span>
              <span><i className="legend-dot legend-dot--violation" /> Missing PPE</span>
            </div>
          </section>

          <section className="panel result-summary-panel">
            <header className="panel-header">
              <div className="panel-header__title">
                <h2>Detection Results</h2>
                <p>One-off image analysis — no events were recorded</p>
              </div>
            </header>

            <div className="result-summary-body">
              <div className="summary-block">
                <h3>Missing PPE summary</h3>
                {missingPpe.length === 0 ? (
                  <p className="empty-state">No missing PPE detected in this image.</p>
                ) : (
                  <div className="ppe-chips">
                    {missingPpe.map((label) => {
                      const { title, icon: Icon } = metaFor(label)
                      return (
                        <span className="ppe-chip" key={label}>
                          <Icon size={14} /> {title}
                          <b>{result.missing_ppe_counts?.[label] ?? 0}</b>
                        </span>
                      )
                    })}
                  </div>
                )}
              </div>

              <div className="summary-block">
                <h3>Detections ({detections.length})</h3>
                {detections.length === 0 ? (
                  <p className="empty-state">No PPE boxes were detected.</p>
                ) : (
                  <div className="detection-list">
                    {detections.map((item, index) => (
                      <article className="detection-row" key={`${item.label}-${index}`}>
                        <span className="detection-row__label">{item.label}</span>
                        <span className="confidence-tag">{Math.round(item.confidence * 100)}%</span>
                        <span className="detection-row__box">
                          [{item.box.x1}, {item.box.y1}, {item.box.x2}, {item.box.y2}]
                        </span>
                      </article>
                    ))}
                  </div>
                )}
              </div>

              <div className="summary-block">
                <h3>Missing PPE detections ({violations.length})</h3>
                {violations.length === 0 ? (
                  <p className="empty-state">No violation boxes were drawn.</p>
                ) : (
                  <div className="detection-list">
                    {violations.map((item, index) => {
                      const { title, icon: Icon } = metaFor(item.label)
                      return (
                        <article className="detection-row detection-row--violation" key={`${item.label}-${index}`}>
                          <span className="detection-row__label"><Icon size={14} /> {title}</span>
                          <span className="confidence-tag">{Math.round(item.confidence * 100)}%</span>
                          <span className="detection-row__box">
                            [{item.box.x1}, {item.box.y1}, {item.box.x2}, {item.box.y2}]
                          </span>
                        </article>
                      )
                    })}
                  </div>
                )}
              </div>

              <p className="controls-note">Live tracking, violation events, statistics, and two-hour reports are unaffected by this check.</p>
            </div>
          </section>
        </div>
      )}
    </div>
  )
}

export default function App() {
  const [activePage, setActivePage] = useState('monitoring')
  const [isMonitoring, setIsMonitoring] = useState(false)
  const [isBusy, setIsBusy] = useState(false)
  const [cameraError, setCameraError] = useState('')
  const [streamKey, setStreamKey] = useState(0)
  const [resolution, setResolution] = useState(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [now, setNow] = useState(new Date())

  const [user, setUser] = useState(null)
  const [authBusy, setAuthBusy] = useState(false)
  const [authError, setAuthError] = useState('')

  const [stats, setStats] = useState(null)
  const [statsError, setStatsError] = useState('')
  const [statsLoading, setStatsLoading] = useState(false)
  const [history, setHistory] = useState({ data: [], current_page: 1, last_page: 1, total: 0 })
  const [historyError, setHistoryError] = useState('')
  const [historyLoading, setHistoryLoading] = useState(false)
  const [filters, setFilters] = useState({ violation_type: '', from: '', to: '' })
  const [showHistory, setShowHistory] = useState(false)

  const [reports, setReports] = useState({ data: [], current_page: 1, last_page: 1, total: 0 })
  const [reportsError, setReportsError] = useState('')
  const [reportsLoading, setReportsLoading] = useState(false)
  const [generatingReport, setGeneratingReport] = useState(false)

  const [imageFileName, setImageFileName] = useState('')
  const [imageResult, setImageResult] = useState(null)
  const [imageLoading, setImageLoading] = useState(false)
  const [imageError, setImageError] = useState('')

  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    let active = true

    getCameraStatus()
      .then((status) => {
        if (!active) return
        if (status.running) setIsMonitoring(true)
        if (status.resolution?.width) setResolution(status.resolution)
      })
      .catch(() => {
        // Service may not be running yet; the Start button will show the error.
      })

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (!getAuthToken()) return
    let active = true

    getCurrentUser()
      .then((data) => {
        if (active) setUser(data.user || data)
      })
      .catch(() => {
        if (!active) return
        clearAuthToken()
        setAuthError('Session expired. Please sign in again.')
      })

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (!user) return
    let active = true

    async function load(initial = false) {
      if (initial) setStatsLoading(true)
      try {
        const data = await getMonitoringStats()
        if (active) { setStats(data); setStatsError('') }
      } catch (error) {
        if (active) setStatsError(error.message)
      } finally {
        if (active && initial) setStatsLoading(false)
      }

      if (initial) setHistoryLoading(true)
      try {
        const data = await getViolationHistory({ ...filters, per_page: 10 })
        if (active) { setHistory(data); setHistoryError('') }
      } catch (error) {
        if (active) setHistoryError(error.message)
      } finally {
        if (active && initial) setHistoryLoading(false)
      }
    }

    load(true)
    const timer = setInterval(() => load(false), 15000)
    return () => { active = false; clearInterval(timer) }
  }, [user, filters])

  useEffect(() => {
    if (!user || activePage !== 'reports') return
    let active = true
    setReportsLoading(true)
    getReports()
      .then((data) => { if (active) { setReports(data); setReportsError('') } })
      .catch((error) => { if (active) setReportsError(error.message) })
      .finally(() => { if (active) setReportsLoading(false) })
    return () => { active = false }
  }, [user, activePage])

  const pageLabel = activePage === 'reports'
    ? 'Reports'
    : activePage === 'image-check'
      ? 'Image Check'
      : 'Live Monitoring'

  const time = now.toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
  const date = now.toLocaleDateString([], {
    weekday: 'long',
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })

  const isAlreadyRunning = (error) =>
    error.status === 409 && error.code === 'CameraAlreadyRunningError'
  const isNotRunning = (error) =>
    error.status === 409 && error.code === 'CameraNotRunningError'

  async function handleLogin(credentials) {
    setAuthBusy(true)
    setAuthError('')
    try {
      const data = await login(credentials)
      setAuthToken(data.token)
      setUser(data.user || (await getCurrentUser()).user)
    } catch (error) {
      setAuthError(error.message)
    } finally {
      setAuthBusy(false)
    }
  }

  async function handleLogout() {
    try {
      await logout()
    } catch {
      // Always clear the local session, even if the token was already revoked.
    }
    clearAuthToken()
    setUser(null)
    setStats(null)
    setHistory({ data: [], current_page: 1, last_page: 1, total: 0 })
    setReports({ data: [], current_page: 1, last_page: 1, total: 0 })
    resetImageCheck()
    setActivePage('monitoring')
  }

  async function handleStart() {
    setIsBusy(true)
    setCameraError('')

    try {
      const status = await startCamera()
      setIsMonitoring(true)
      setResolution(status.resolution)
      setStreamKey((key) => key + 1)
    } catch (error) {
      if (isAlreadyRunning(error)) {
        setIsMonitoring(true)
        getCameraStatus()
          .then((status) => setResolution(status.resolution))
          .catch(() => {})
      } else {
        setCameraError(error.message)
      }
    } finally {
      setIsBusy(false)
    }
  }

  async function handleStop() {
    setIsBusy(true)
    setCameraError('')

    try {
      await stopCamera()
      setIsMonitoring(false)
    } catch (error) {
      if (isNotRunning(error)) {
        setIsMonitoring(false)
      } else {
        setCameraError(error.message)
      }
    } finally {
      setIsBusy(false)
    }
  }

  async function handleStreamError() {
    setCameraError('Camera stream disconnected. Restart monitoring to try again.')

    try {
      await stopCamera()
    } catch {
      // Service may already be stopped; reset the UI either way.
    }

    setIsMonitoring(false)
  }

  function handleFilter(key, value) {
    setFilters((current) => ({ ...current, [key]: value }))
  }

  async function handleLoadMore() {
    setHistoryLoading(true)
    try {
      const data = await getViolationHistory({
        ...filters,
        per_page: 10,
        page: history.current_page + 1,
      })
      setHistory((current) => ({ ...data, data: [...current.data, ...data.data] }))
    } catch (error) {
      setHistoryError(error.message)
    } finally {
      setHistoryLoading(false)
    }
  }

  async function handleViewEvidence(item) {
    try {
      const blob = await getViolationEvidence(item.id)
      const url = URL.createObjectURL(blob)
      const preview = window.open(url, '_blank', 'noopener,noreferrer')
      if (!preview) window.location.assign(url)
      window.setTimeout(() => URL.revokeObjectURL(url), 60000)
    } catch (error) {
      setHistoryError(error.message)
    }
  }

  async function handleGenerateReport() {
    setGeneratingReport(true)
    setReportsError('')
    try {
      await generateReport({ hours: 2 })
      const data = await getReports()
      setReports(data)
    } catch (error) {
      setReportsError(error.message)
    } finally {
      setGeneratingReport(false)
    }
  }

  async function handleDownloadReport(report) {
    try {
      const blob = await downloadReport(report.id)
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `safety-report-${report.id}.pdf`
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 60000)
    } catch (error) {
      setReportsError(error.message)
    }
  }

  function resetImageCheck() {
    setImageFileName('')
    setImageResult(null)
    setImageError('')
    setImageLoading(false)
  }

  async function handleImageFile(file) {
    if (!file) return

    setImageFileName(file.name)
    setImageResult(null)
    setImageError('')

    if (!['image/jpeg', 'image/png'].includes(file.type)) {
      setImageError('Choose a JPEG or PNG image.')
      return
    }
    if (file.size > 10 * 1024 * 1024) {
      setImageError('Image is larger than the 10 MB limit.')
      return
    }

    setImageLoading(true)
    try {
      const data = await checkImage(file)
      setImageResult(data)
    } catch (error) {
      setImageError(error.message)
    } finally {
      setImageLoading(false)
    }
  }

  function handleViewHistory() {
    setShowHistory(true)
    document.getElementById('violation-history')?.scrollIntoView({ behavior: 'smooth' })
  }

  const statCards = [
    {
      label: 'Violation Events',
      value: stats ? stats.events_today : '—',
      note: stats ? `${stats.total_events} recorded all-time` : 'Connect to Laravel to see statistics',
      icon: AlertTriangle,
      tone: 'amber',
    },
    {
      label: 'Workers Tracked',
      value: stats ? stats.unique_workers : '—',
      note: 'Temporary camera IDs',
      icon: Users,
      tone: 'blue',
    },
    {
      label: 'Avg Confidence',
      value: stats && stats.average_confidence !== null
        ? `${Math.round(Number(stats.average_confidence) * 100)}%`
        : '—',
      note: stats ? `Last event ${formatTime(stats.last_event_at)}` : 'Awaiting backend data',
      icon: CheckCircle2,
      tone: 'green',
    },
  ]

  return (
    <div className="app-shell">
      <Sidebar
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        user={user}
        onLogin={handleLogin}
        onLogout={handleLogout}
        authBusy={authBusy}
        authError={authError}
        activePage={activePage}
        onNavigate={setActivePage}
      />

      <main className="main-content">
        <header className="topbar">
          <div className="topbar__left">
            <button
              className="menu-button"
              type="button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
            >
              <Menu size={22} />
            </button>
            <div>
              <p className="breadcrumb">Overview / {pageLabel}</p>
              <h1 className="topbar__title">{pageLabel}</h1>
            </div>
          </div>
          <div className="topbar__right">
            <div className="date-pill">
              <Clock3 size={15} />
              <span>{date}</span>
            </div>
            <button className="icon-button" type="button" aria-label="Notifications">
              <Bell size={19} />
              <span className="notification-dot" />
            </button>
            <div className="topbar-avatar">{initials(user?.name || 'Guest')}</div>
          </div>
        </header>

        {activePage === 'reports' ? (
          <ReportsPage
            reports={reports}
            loading={reportsLoading}
            error={reportsError}
            onGenerate={user ? handleGenerateReport : null}
            generating={generatingReport}
            onDownload={handleDownloadReport}
          />
        ) : activePage === 'image-check' ? (
          <ImageCheckPage
            user={user}
            fileName={imageFileName}
            result={imageResult}
            loading={imageLoading}
            error={imageError}
            onFile={handleImageFile}
            onReset={resetImageCheck}
          />
        ) : (
        <div className="page-content">
          <div className="page-intro">
            <div>
              <h2>Kitchen Safety Overview</h2>
              <p>Monitor worker PPE compliance in real time from your dashboard.</p>
            </div>
            <div className={`page-status ${isMonitoring ? 'page-status--active' : ''}`}>
              <span />
              {isMonitoring ? 'Session Active' : 'System Ready'}
            </div>
          </div>

          {statsError && <p className="data-error" role="alert">{statsError}</p>}
          {statsLoading && <p className="empty-state">Loading monitoring data…</p>}

          <section className="stats-grid" aria-label="Monitoring statistics">
            {statCards.map((stat) => (
              <StatCard key={stat.label} {...stat} />
            ))}
          </section>

          <div className="workspace-grid">
            <CameraFeed
              isMonitoring={isMonitoring}
              time={time}
              streamKey={streamKey}
              onStreamError={handleStreamError}
              resolution={resolution}
            />
            <div className="side-column">
              <MonitoringControls
                isMonitoring={isMonitoring}
                isBusy={isBusy}
                error={cameraError}
                onStart={handleStart}
                onStop={handleStop}
              />
              <CurrentViolations
                violations={history.data}
                total={history.total}
                error={historyError}
                onViewHistory={handleViewHistory}
              />
            </div>
          </div>

          {showHistory && (
            <ViolationHistory
              rows={history.data}
              total={history.total}
              currentPage={history.current_page}
              lastPage={history.last_page}
              loading={historyLoading}
              error={historyError}
              filters={filters}
              onFilter={handleFilter}
              onLoadMore={handleLoadMore}
              onViewEvidence={handleViewEvidence}
            />
          )}
        </div>
        )}
      </main>
    </div>
  )
}
