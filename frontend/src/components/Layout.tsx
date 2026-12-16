import React from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bot,
  Building2,
  Flame,
  LayoutDashboard,
  LogIn,
  LogOut,
  Map,
  Radio,
  Settings,
  ShieldAlert,
  Users,
  Volume2,
  VolumeX,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useApp } from '../context/AppContext';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/map', label: 'Live Evacuation Map', icon: Map },
  { to: '/simulation', label: 'Disaster Simulation', icon: Flame },
  { to: '/evacuation', label: 'Evacuation Queue', icon: Users },
  { to: '/buildings', label: 'Building Studio', icon: Building2 },
  { to: '/analytics', label: 'Analytics & Reports', icon: BarChart3 },
  { to: '/assistant', label: 'AI Assistant', icon: Bot },
  { to: '/settings', label: 'Settings & Audit', icon: Settings },
];

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, logout } = useAuth();
  const {
    buildings,
    selectedBuildingId,
    setSelectedBuildingId,
    overview,
    notifications,
    wsConnected,
    voiceEnabled,
    setVoiceEnabled,
    offlineMode,
  } = useApp();
  const navigate = useNavigate();

  const latestCritical = notifications.find((n) => n.severity === 'critical' && !n.is_read);

  return (
    <div className="min-h-screen flex bg-navy-950 text-slate-100">
      {/* Sidebar */}
      <aside className="w-64 shrink-0 bg-navy-900 border-r border-navy-700/70 flex flex-col">
        <div
          onClick={() => navigate('/')}
          className="px-5 py-4 border-b border-navy-700/70 flex items-center gap-3 cursor-pointer hover:bg-navy-800/50 transition"
        >
          <div className="w-9 h-9 rounded-lg bg-red-500/20 border border-red-500/40 flex items-center justify-center">
            <ShieldAlert className="w-5 h-5 text-red-400" />
          </div>
          <div>
            <div className="font-bold tracking-tight text-white text-xs leading-tight">AI-Powered Emergency Evacuation System</div>
            <div className="text-[11px] text-slate-400">Command Center</div>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                  isActive
                    ? 'bg-blue-600/20 text-blue-300 border border-blue-500/40'
                    : 'text-slate-300 hover:bg-navy-800 hover:text-white border border-transparent'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-navy-700/70 space-y-3">
          {user ? (
            <div className="bg-navy-800/80 rounded-lg p-3 border border-navy-700">
              <div className="text-xs font-semibold text-white truncate">{user.full_name}</div>
              <div className="text-[11px] text-slate-400 truncate">{user.email}</div>
              <div className="mt-2 flex items-center justify-between">
                <span className="px-2 py-0.5 text-[10px] uppercase font-semibold rounded bg-blue-500/20 text-blue-300 border border-blue-500/30">
                  {user.role}
                </span>
                <button
                  onClick={() => {
                    logout();
                    navigate('/auth');
                  }}
                  className="text-xs text-slate-400 hover:text-red-400 flex items-center gap-1"
                >
                  <LogOut className="w-3.5 h-3.5" /> Sign out
                </button>
              </div>
            </div>
          ) : (
            <button
              onClick={() => navigate('/auth')}
              className="w-full py-2 px-3 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium flex items-center justify-center gap-2 transition"
            >
              <LogIn className="w-4 h-4" /> Coordinator Sign In
            </button>
          )}
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Command Header */}
        <header className="h-14 bg-navy-900/90 backdrop-blur border-b border-navy-700/70 px-6 flex items-center justify-between gap-4 sticky top-0 z-20">
          <div className="flex items-center gap-3 min-w-0">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 hidden sm:inline">
              Active Facility:
            </span>
            <select
              value={selectedBuildingId}
              onChange={(e) => setSelectedBuildingId(Number(e.target.value))}
              className="bg-navy-800 border border-navy-600 rounded-lg px-3 py-1.5 text-sm text-white focus:outline-none focus:border-blue-500"
            >
              {buildings.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name} ({b.num_floors}F)
                </option>
              ))}
            </select>

            {overview && (
              <span
                className={`hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border ${
                  overview.active_hazards_count > 0
                    ? 'bg-red-500/15 text-red-300 border-red-500/40'
                    : 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40'
                }`}
              >
                <Activity className="w-3.5 h-3.5" />
                {overview.active_hazards_count > 0
                  ? `${overview.active_hazards_count} Active Hazard(s)`
                  : 'All Zones Normal'}
              </span>
            )}
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={() => setVoiceEnabled(!voiceEnabled)}
              title="Toggle Voice Emergency Alerts"
              className={`px-2.5 py-1.5 rounded-lg border text-xs font-medium flex items-center gap-1.5 transition ${
                voiceEnabled
                  ? 'bg-amber-500/20 border-amber-500/40 text-amber-300'
                  : 'bg-navy-800 border-navy-700 text-slate-400 hover:text-white'
              }`}
            >
              {voiceEnabled ? <Volume2 className="w-3.5 h-3.5" /> : <VolumeX className="w-3.5 h-3.5" />}
              <span className="hidden sm:inline">{voiceEnabled ? 'Voice On' : 'Voice Off'}</span>
            </button>

            <div
              className={`px-2.5 py-1.5 rounded-lg border text-xs font-medium flex items-center gap-1.5 ${
                offlineMode
                  ? 'bg-orange-500/20 border-orange-500/40 text-orange-300'
                  : wsConnected
                  ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
                  : 'bg-navy-800 border-navy-700 text-slate-400'
              }`}
            >
              {offlineMode ? (
                <>
                  <WifiOff className="w-3.5 h-3.5" /> Offline Cache
                </>
              ) : wsConnected ? (
                <>
                  <Radio className="w-3.5 h-3.5 animate-pulse" /> Live WS
                </>
              ) : (
                <>
                  <Wifi className="w-3.5 h-3.5" /> Polling
                </>
              )}
            </div>
          </div>
        </header>

        {/* Critical Emergency Warning Banner */}
        {latestCritical && (
          <div className="bg-red-950/90 border-b border-red-500/50 px-6 py-2.5 flex items-center justify-between gap-4">
            <div className="flex items-center gap-2.5 text-sm text-red-200">
              <AlertTriangle className="w-4 h-4 text-red-400 shrink-0 animate-pulse" />
              <span className="font-semibold">{latestCritical.title}:</span>
              <span className="text-red-100/90 truncate">{latestCritical.message}</span>
            </div>
            <button
              onClick={() => navigate('/simulation')}
              className="text-xs px-3 py-1 rounded bg-red-600 hover:bg-red-500 text-white font-semibold shrink-0"
            >
              Inspect Hazard
            </button>
          </div>
        )}

        <main className="flex-1 p-6 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
};
