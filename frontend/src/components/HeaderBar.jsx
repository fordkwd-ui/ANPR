import React from 'react';
import {
  Shield,
  Camera,
  HardDrive,
  Activity,
  RefreshCw,
  Calendar,
  Volume2,
  VolumeX,
  PlusCircle,
  Users,
  LogOut,
  LogIn,
} from 'lucide-react';

export function HeaderBar({
  wsConnected,
  health,
  latency,
  activeTab,
  setActiveTab,
  liveCount,
  totalCount,
  audioEnabled,
  setAudioEnabled,
  demoMode,
  isSimulating,
  currentUser,
  onHeartbeatPing,
  onGenerateDemoPass,
  onOpenCapture,
  onOpenUsers,
  onLogout,
}) {
  const edgeOnline = Boolean(wsConnected && health.online);

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur supports-[backdrop-filter]:bg-white/85">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-700 text-white shadow-sm">
            <Shield size={18} />
          </div>
          <div>
            <div className="flex items-center gap-2 text-sm font-bold tracking-tight text-slate-900">
              <span>ANPR Gate Monitor</span>
              {demoMode && (
                <span className="rounded-full border border-amber-300 bg-amber-100 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-amber-900">
                  Demo Mode
                </span>
              )}
            </div>
            <div className="text-[11px] font-medium text-slate-500">
              {demoMode ? 'Isolated Demo Environment' : 'Tailscale RTSP • Live Gate Register'}
            </div>
          </div>
        </div>

        <div className="hidden lg:flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50/80 px-2.5 py-1 text-xs">
          <button
            type="button"
            onClick={onHeartbeatPing}
            title="Sync edge telemetry"
            className="inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 font-medium text-slate-700 hover:bg-white transition cursor-pointer"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                edgeOnline ? 'bg-emerald-500 animate-pulse' : 'bg-slate-300'
              }`}
            />
            <span>Worker: {edgeOnline ? 'Online' : 'Standby'}</span>
          </button>

          <span className="h-3.5 w-px bg-slate-200" />

          <span className="inline-flex items-center gap-1 px-1.5 text-slate-600">
            <Camera size={12} className={health.online && health.camera_a_ok ? 'text-emerald-600' : 'text-slate-400'} />
            <span>RTSP: {health.online && health.camera_a_ok ? 'Active' : 'Idle'}</span>
          </span>

          <span className="h-3.5 w-px bg-slate-200" />

          <span className="inline-flex items-center gap-1 px-1.5 font-mono text-[11px] text-slate-500">
            <HardDrive size={12} />
            <span>{health.online ? `${health.disk_used_pct || 0}%` : '--'}</span>
          </span>

          <span className="inline-flex items-center gap-1 px-1.5 font-mono text-[11px] text-slate-500">
            <Activity size={12} />
            <span>{latency !== null ? `${latency}ms` : '--'}</span>
          </span>

          <button
            type="button"
            onClick={onHeartbeatPing}
            title="Refresh connection status"
            className="ml-0.5 rounded-full p-1 text-slate-400 hover:bg-white hover:text-slate-700 transition cursor-pointer"
          >
            <RefreshCw size={11} />
          </button>
        </div>

        <nav
          aria-label="Dashboard Views"
          className="inline-flex items-center rounded-lg border border-slate-200 bg-slate-100/80 p-0.5"
        >
          <button
            type="button"
            onClick={() => setActiveTab('live_24h')}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
              activeTab === 'live_24h'
                ? 'bg-white text-slate-900 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            <span>Live (24h)</span>
            <span className="rounded-full bg-slate-100 px-1.5 py-0.2 text-[10px] font-bold text-slate-700 tabular-nums">
              {liveCount}
            </span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('archives')}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
              activeTab === 'archives'
                ? 'bg-white text-slate-900 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Calendar size={13} />
            <span>Archives</span>
            <span className="rounded-full bg-slate-100 px-1.5 py-0.2 text-[10px] font-bold text-slate-700 tabular-nums">
              {totalCount}
            </span>
          </button>
        </nav>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setAudioEnabled(!audioEnabled)}
            title={audioEnabled ? 'Mute chime alert' : 'Enable chime alert'}
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 transition cursor-pointer"
          >
            {audioEnabled ? <Volume2 size={15} className="text-emerald-700" /> : <VolumeX size={15} className="text-slate-400" />}
          </button>

          {demoMode && currentUser?.role === 'admin' && (
            <button
              type="button"
              disabled={isSimulating}
              onClick={onGenerateDemoPass}
              title="Generate a synthetic sample vehicle pass (Demo Mode)"
              className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-900 hover:bg-amber-100 disabled:opacity-60 transition cursor-pointer"
            >
              <PlusCircle size={13} />
              <span>{isSimulating ? 'Generating...' : 'Sample Pass'}</span>
            </button>
          )}

          <button
            type="button"
            onClick={onOpenCapture}
            title="Capture or upload vehicle image for OCR"
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white shadow-xs hover:bg-emerald-800 transition cursor-pointer"
          >
            <Camera size={14} />
            <span>Snap Photo</span>
          </button>

          {currentUser?.role === 'admin' && (
            <button
              type="button"
              onClick={onOpenUsers}
              title="Manage authorized staff accounts"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition cursor-pointer"
            >
              <Users size={13} />
              <span className="hidden sm:inline">Accounts</span>
            </button>
          )}

          {currentUser ? (
            <div className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1">
              <div className="flex h-6 w-6 items-center justify-center rounded-md bg-slate-900 text-[10px] font-bold text-white">
                {currentUser.username ? currentUser.username.slice(0, 2).toUpperCase() : 'OP'}
              </div>
              <span className="hidden md:inline text-xs font-medium text-slate-700">
                {currentUser.username}
                <span className="ml-1 text-[11px] text-slate-400">({currentUser.role})</span>
              </span>
              <button
                type="button"
                onClick={onLogout}
                title="Sign out"
                className="rounded p-1 text-slate-400 hover:bg-white hover:text-slate-700 transition cursor-pointer"
              >
                <LogOut size={13} />
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={onLogout}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 transition cursor-pointer"
            >
              <LogIn size={13} />
              <span>Sign In</span>
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
