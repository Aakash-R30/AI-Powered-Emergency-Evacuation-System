import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertOctagon,
  CheckCircle2,
  DoorOpen,
  Flame,
  Play,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  StepForward,
  Users,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import { GridMap } from '../components/GridMap';

export const DashboardPage: React.FC = () => {
  const { buildingDetail, overview, notifications, selectedBuildingId, refreshAll, algorithm } = useApp();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [floorIdx, setFloorIdx] = useState(0);
  const [busy, setBusy] = useState(false);
  const [actionMsg, setActionMsg] = useState('');

  const runAction = async (fn: () => Promise<any>, msg: string) => {
    setBusy(true);
    setActionMsg('');
    try {
      await fn();
      await refreshAll();
      setActionMsg(msg);
    } catch (e: any) {
      setActionMsg(e.message || 'Action requires coordinator/admin sign-in');
    } finally {
      setBusy(false);
    }
  };

  if (!buildingDetail || !overview) {
    return (
      <div className="p-8 text-center text-slate-400">
        Loading live command center telemetry from backend...
      </div>
    );
  }

  const activeFloor = buildingDetail.floors[floorIdx] || buildingDetail.floors[0];

  const kpis = [
    {
      label: 'Total Occupants',
      value: overview.total_people,
      icon: Users,
      accent: 'text-blue-400 border-blue-500/30 bg-blue-500/10',
    },
    {
      label: 'Evacuated Safely',
      value: `${overview.evacuated_people} (${overview.completion_percentage}%)`,
      icon: CheckCircle2,
      accent: 'text-emerald-400 border-emerald-500/30 bg-emerald-500/10',
    },
    {
      label: 'Remaining Inside',
      value: overview.remaining_people,
      icon: Activity,
      accent: 'text-amber-400 border-amber-500/30 bg-amber-500/10',
    },
    {
      label: 'Active Hazards',
      value: overview.active_hazards_count,
      icon: Flame,
      accent: 'text-red-400 border-red-500/30 bg-red-500/10',
    },
    {
      label: 'Safe Exits Open',
      value: overview.safe_exits_count,
      icon: DoorOpen,
      accent: 'text-emerald-400 border-emerald-500/30 bg-emerald-500/10',
    },
    {
      label: 'Blocked Exits',
      value: overview.blocked_exits_count,
      icon: AlertOctagon,
      accent: 'text-orange-400 border-orange-500/30 bg-orange-500/10',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header & Quick Command Bar */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">{buildingDetail.name} — Command Overview</h1>
          <p className="text-sm text-slate-400">
            Status: <span className="uppercase font-semibold text-blue-300">{overview.session_status}</span> · Response Score:{' '}
            <span className="font-semibold text-emerald-400">{overview.performance_score}/100</span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            disabled={busy || !user}
            onClick={() => runAction(() => api.startEvacuation(selectedBuildingId, algorithm), 'Evacuation started & routes calculated.')}
            className="px-3.5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 text-white text-xs font-semibold flex items-center gap-1.5"
          >
            <Play className="w-3.5 h-3.5" /> Start Evacuation
          </button>
          <button
            disabled={busy || !user}
            onClick={() => runAction(() => api.stepEvacuation(selectedBuildingId, 1, 1.0, true), 'Simulation advanced 1 tick.')}
            className="px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-40 text-white text-xs font-semibold flex items-center gap-1.5"
          >
            <StepForward className="w-3.5 h-3.5" /> Step Tick
          </button>
          <button
            disabled={busy || !user}
            onClick={() => runAction(() => api.reroute(selectedBuildingId, algorithm), 'Routes dynamically recalculated.')}
            className="px-3.5 py-2 rounded-lg bg-navy-800 hover:bg-navy-700 border border-navy-600 disabled:opacity-40 text-white text-xs font-semibold flex items-center gap-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Reroute ({algorithm.toUpperCase()})
          </button>
          <button
            disabled={busy || !user}
            onClick={() => runAction(() => api.resetEvacuation(selectedBuildingId), 'Simulation reset to initial state.')}
            className="px-3.5 py-2 rounded-lg bg-navy-800 hover:bg-navy-700 border border-navy-600 disabled:opacity-40 text-slate-300 text-xs font-semibold flex items-center gap-1.5"
          >
            <RotateCcw className="w-3.5 h-3.5" /> Reset
          </button>
        </div>
      </div>

      {!user && (
        <div className="p-3 rounded-xl bg-blue-500/10 border border-blue-500/30 text-xs text-blue-200 flex items-center justify-between">
          <span>Viewing live backend telemetry in read-only mode. Sign in to control simulations, hazards, and buildings.</span>
          <button onClick={() => navigate('/auth')} className="px-3 py-1 rounded bg-blue-600 text-white font-semibold">
            Sign In
          </button>
        </div>
      )}

      {actionMsg && (
        <div className="p-3 rounded-xl bg-navy-800 border border-navy-600 text-xs text-slate-200">{actionMsg}</div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
        {kpis.map((k) => {
          const Icon = k.icon;
          return (
            <div key={k.label} className="bg-navy-900 border border-navy-700/80 rounded-xl p-4">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs text-slate-400 font-medium">{k.label}</span>
                <div className={`w-7 h-7 rounded-lg border flex items-center justify-center ${k.accent}`}>
                  <Icon className="w-3.5 h-3.5" />
                </div>
              </div>
              <div className="text-xl font-bold text-white">{k.value}</div>
            </div>
          );
        })}
      </div>

      {/* Main Split: Live Floor Grid + Alerts & Sensors */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2 bg-navy-900 border border-navy-700/80 rounded-2xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-white">Live Spatial Grid Preview</h2>
              <p className="text-xs text-slate-400">Real-time occupant positions, active hazard zones, and safety-weighted routes</p>
            </div>
            <div className="flex items-center gap-2">
              {buildingDetail.floors.map((f, idx) => (
                <button
                  key={f.id}
                  onClick={() => setFloorIdx(idx)}
                  className={`px-3 py-1 rounded-lg text-xs font-semibold border transition ${
                    idx === floorIdx
                      ? 'bg-blue-600 border-blue-500 text-white'
                      : 'bg-navy-800 border-navy-700 text-slate-300 hover:text-white'
                  }`}
                >
                  F{f.floor_number}
                </button>
              ))}
              <button
                onClick={() => navigate('/map')}
                className="px-3 py-1 rounded-lg text-xs font-semibold bg-navy-800 border border-navy-600 text-blue-300 hover:bg-navy-700"
              >
                Full Map
              </button>
            </div>
          </div>

          {activeFloor && <GridMap building={buildingDetail} floor={activeFloor} cellSize={24} />}
        </div>

        <div className="space-y-6">
          {/* Live Notifications */}
          <div className="bg-navy-900 border border-navy-700/80 rounded-2xl p-5">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-base font-semibold text-white flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 text-red-400" /> Event & Alert Feed
              </h2>
              <span className="text-xs text-slate-400">{notifications.length} events</span>
            </div>
            <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
              {notifications.slice(0, 8).map((n) => (
                <div
                  key={n.id}
                  className={`p-3 rounded-xl border text-xs ${
                    n.severity === 'critical'
                      ? 'bg-red-500/10 border-red-500/30 text-red-200'
                      : n.severity === 'warning'
                      ? 'bg-orange-500/10 border-orange-500/30 text-orange-200'
                      : n.severity === 'safe'
                      ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200'
                      : 'bg-navy-800 border-navy-700 text-slate-300'
                  }`}
                >
                  <div className="font-semibold">{n.title}</div>
                  <div className="text-[11px] opacity-85 mt-0.5">{n.message}</div>
                </div>
              ))}
            </div>
          </div>

          {/* IoT Sensor Telemetry */}
          <div className="bg-navy-900 border border-navy-700/80 rounded-2xl p-5">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-base font-semibold text-white">IoT Sensor Telemetry</h2>
              <button
                onClick={() => runAction(() => api.simulateSensors(selectedBuildingId), 'Simulated IoT sensor tick.')}
                className="text-xs px-2.5 py-1 rounded bg-navy-800 border border-navy-600 text-blue-300 hover:bg-navy-700"
              >
                Sample Sensors
              </button>
            </div>
            <div className="space-y-2 max-h-56 overflow-y-auto">
              {buildingDetail.sensors.map((s) => (
                <div
                  key={s.id}
                  className="flex items-center justify-between p-2.5 rounded-lg bg-navy-950 border border-navy-800 text-xs"
                >
                  <div>
                    <div className="font-semibold text-white">{s.sensor_code}</div>
                    <div className="text-[11px] text-slate-400 capitalize">
                      {s.sensor_type.replace('_', ' ')} · ({s.row},{s.col})
                    </div>
                  </div>
                  <div className="text-right">
                    <div className={`font-mono font-bold ${s.status === 'alert' ? 'text-red-400' : 'text-emerald-400'}`}>
                      {s.last_reading} {s.unit}
                    </div>
                    <div className="text-[10px] uppercase text-slate-400">{s.status}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
