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

const navItems = [
  { label: 'Dashboard', icon: LayoutDashboard },
  { label: 'Live Monitoring', icon: Camera, active: true },
  { label: 'Reports', icon: BarChart3 },
  { label: 'Settings', icon: Settings },
]

const stats = [
  {
    label: 'Workers Detected',
    value: '12',
    note: 'Across 3 active zones',
    icon: Users,
    tone: 'blue',
  },
  {
    label: 'PPE Violations',
    value: '3',
    note: 'Requires attention',
    icon: AlertTriangle,
    tone: 'amber',
  },
  {
    label: 'Compliant Workers',
    value: '9',
    note: '75% compliance rate',
    icon: CheckCircle2,
    tone: 'green',
  },
]

const violations = [
  {
    id: 'V-1042',
    title: 'Missing Gloves',
    worker: 'Worker #04',
    location: 'Prep Station 2',
    time: '10:42 AM',
    severity: 'High',
    icon: Hand,
  },
  {
    id: 'V-1041',
    title: 'Missing Masks',
    worker: 'Worker #07',
    location: 'Cooking Line',
    time: '10:39 AM',
    severity: 'Medium',
    icon: Wind,
  },
  {
    id: 'V-1039',
    title: 'Missing Hairnets',
    worker: 'Worker #12',
    location: 'Assembly Area',
    time: '10:31 AM',
    severity: 'Low',
    icon: HardHat,
  },
]

function Sidebar({ isOpen, onClose }) {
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
          {navItems.map(({ label, icon: Icon, active }) => (
            <button
              key={label}
              type="button"
              className={`nav-item ${active ? 'nav-item--active' : ''}`}
              aria-current={active ? 'page' : undefined}
              onClick={onClose}
            >
              <Icon size={19} strokeWidth={1.9} />
              <span>{label}</span>
              {active && <span className="nav-item__dot" />}
            </button>
          ))}
        </nav>

        <div className="sidebar__footer">
          <div className="system-card">
            <div className="system-card__icon">
              <Activity size={17} />
            </div>
            <div>
              <p className="system-card__title">System Status</p>
              <p className="system-card__text">All sensors online</p>
            </div>
          </div>
          <div className="user-card">
            <div className="avatar">AM</div>
            <div className="user-card__info">
              <p className="user-card__name">Ahmed Mohammed</p>
              <p className="user-card__role">Safety Manager</p>
            </div>
          </div>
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

function CameraFeed({ isMonitoring, time }) {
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
        <div className={`feed-badge ${isMonitoring ? 'feed-badge--live' : ''}`}>
          <span className="feed-badge__dot" />
          {isMonitoring ? 'MONITORING' : 'STANDBY'}
        </div>
        <div className="camera-feed__time">{time}</div>

        <div className="camera-feed__center">
          <div className="camera-icon-ring">
            <Camera size={34} strokeWidth={1.6} />
          </div>
          <h3>Camera Preview</h3>
          <p>Live feed will appear here once a camera is connected.</p>
          <span className="preview-tag">UI PREVIEW · NO CAMERA CONNECTED</span>
        </div>

        {isMonitoring && <div className="scan-line" aria-hidden="true" />}

        <div className="camera-feed__footer">
          <div className="feed-location">
            <MapPin size={15} />
            <span>Kitchen Main · Zone A</span>
          </div>
          <span className="feed-resolution">1920 × 1080</span>
        </div>
      </div>
    </section>
  )
}

function MonitoringControls({ isMonitoring, onStart, onStop }) {
  return (
    <section className="panel controls-panel">
      <header className="panel-header">
        <div className="panel-header__title">
          <h2>Monitoring Controls</h2>
          <p>Manage the detection session</p>
        </div>
      </header>

      <div className="controls-body">
        <div className="control-status">
          <div className={`control-status__indicator ${isMonitoring ? 'control-status__indicator--live' : ''}`}>
            <span />
          </div>
          <div>
            <p className="control-status__title">
              {isMonitoring ? 'Monitoring is active' : 'Monitoring is stopped'}
            </p>
            <p className="control-status__text">
              {isMonitoring
                ? 'Detection session is running in preview mode.'
                : 'Start a session to preview the monitoring workflow.'}
            </p>
          </div>
        </div>

        <div className="control-buttons">
          <button
            type="button"
            className="btn btn--start"
            onClick={onStart}
            disabled={isMonitoring}
          >
            <Play size={18} fill="currentColor" />
            Start Monitoring
          </button>
          <button
            type="button"
            className="btn btn--stop"
            onClick={onStop}
            disabled={!isMonitoring}
          >
            <Square size={16} fill="currentColor" />
            Stop Monitoring
          </button>
        </div>

        <p className="controls-note">
          Camera and AI detection are not connected yet. This area is a UI preview only.
        </p>
      </div>
    </section>
  )
}

function CurrentViolations() {
  return (
    <section className="panel violations-panel">
      <header className="panel-header">
        <div className="panel-header__title">
          <h2>Current Violations</h2>
          <p>PPE issues detected in the latest scan</p>
        </div>
        <span className="count-badge">{violations.length}</span>
      </header>

      <div className="violation-list">
        {violations.map(({ id, title, worker, location, time, severity, icon: Icon }) => (
          <article className="violation-item" key={id}>
            <div className={`violation-icon violation-icon--${severity.toLowerCase()}`}>
              <Icon size={19} strokeWidth={2} />
            </div>
            <div className="violation-info">
              <div className="violation-info__top">
                <h3>{title}</h3>
                <span className={`severity severity--${severity.toLowerCase()}`}>{severity}</span>
              </div>
              <p className="violation-meta">
                {worker} <span>·</span> {location}
              </p>
              <p className="violation-time">
                <Clock3 size={13} /> {time}
              </p>
            </div>
          </article>
        ))}
      </div>

      <button type="button" className="view-all">
        View violation history <span aria-hidden="true">→</span>
      </button>
    </section>
  )
}

export default function App() {
  const [isMonitoring, setIsMonitoring] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [now, setNow] = useState(new Date())

  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(timer)
  }, [])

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

  return (
    <div className="app-shell">
      <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />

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
              <p className="breadcrumb">Overview / Live Monitoring</p>
              <h1 className="topbar__title">Live Monitoring</h1>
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
            <div className="topbar-avatar">AM</div>
          </div>
        </header>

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

          <section className="stats-grid" aria-label="Monitoring statistics">
            {stats.map((stat) => (
              <StatCard key={stat.label} {...stat} />
            ))}
          </section>

          <div className="workspace-grid">
            <CameraFeed isMonitoring={isMonitoring} time={time} />
            <div className="side-column">
              <MonitoringControls
                isMonitoring={isMonitoring}
                onStart={() => setIsMonitoring(true)}
                onStop={() => setIsMonitoring(false)}
              />
              <CurrentViolations />
            </div>
          </div>
        </div>
      </main>
    </div>
  )
}
