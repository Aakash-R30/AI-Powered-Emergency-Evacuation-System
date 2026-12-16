import React, { useEffect, useState } from 'react';
import { Save, Settings, Shield, Users } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';

export const SettingsPage: React.FC = () => {
  const { user } = useAuth();
  const [hazardWeights, setHazardWeights] = useState<Record<string, number>>({});
  const [priorityCfg, setPriorityCfg] = useState<any>({});
  const [notifPrefs, setNotifPrefs] = useState<any>({});
  const [sensorCfg, setSensorCfg] = useState<any>({});
  const [usersList, setUsersList] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [msg, setMsg] = useState('');

  useEffect(() => {
    api.getSettings().then((s) => {
      setHazardWeights(s.hazard_weights || {});
      setPriorityCfg(s.priority_config || {});
      setNotifPrefs(s.notification_preferences || {});
      setSensorCfg(s.sensor_settings || {});
    });
    api.getAuditLogs().then(setAuditLogs).catch(() => {});
    if (user && (user.role === 'admin' || user.role === 'coordinator')) {
      api.listUsers().then(setUsersList).catch(() => {});
    }
  }, [user]);

  const saveConfig = async (key: string, value: any) => {
    setMsg('');
    try {
      await api.updateSetting(key, value);
      setMsg(`Saved ${key.replace('_', ' ')} successfully.`);
    } catch (err: any) {
      setMsg(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <Settings className="w-6 h-6 text-blue-400" /> System Configuration, Users & Audit Logs
        </h1>
        <p className="text-sm text-slate-400">Configure hazard weights, evacuation priority scoring, sensor thresholds, and RBAC.</p>
      </div>

      {msg && <div className="p-3 rounded-xl bg-emerald-500/15 border border-emerald-500/30 text-xs text-emerald-300">{msg}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Hazard Weights */}
        <div className="bg-navy-900 border border-navy-700 rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-white">Configurable Hazard Weights</h2>
            <button
              onClick={() => saveConfig('hazard_weights', hazardWeights)}
              className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold flex items-center gap-1"
            >
              <Save className="w-3.5 h-3.5" /> Save
            </button>
          </div>
          <div className="grid grid-cols-2 gap-3">
            {Object.entries(hazardWeights).map(([k, v]) => (
              <div key={k} className="p-3 rounded-xl bg-navy-950 border border-navy-800">
                <label className="block text-xs text-slate-400 capitalize mb-1">{k.replace('_', ' ')}</label>
                <input
                  type="number"
                  step="0.5"
                  min={1}
                  max={15}
                  value={v}
                  onChange={(e) => setHazardWeights({ ...hazardWeights, [k]: Number(e.target.value) })}
                  className="w-full px-2.5 py-1.5 rounded bg-navy-900 border border-navy-700 text-xs text-white"
                />
              </div>
            ))}
          </div>
        </div>

        {/* Priority Weights */}
        <div className="bg-navy-900 border border-navy-700 rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-white">Priority Scoring Weights</h2>
            <button
              onClick={() => saveConfig('priority_config', priorityCfg)}
              className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold flex items-center gap-1"
            >
              <Save className="w-3.5 h-3.5" /> Save
            </button>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs text-slate-400 mb-1">Hazard Proximity</label>
              <input
                type="number"
                value={priorityCfg.hazard_proximity_weight ?? 25}
                onChange={(e) => setPriorityCfg({ ...priorityCfg, hazard_proximity_weight: Number(e.target.value) })}
                className="w-full px-2.5 py-1.5 rounded bg-navy-950 border border-navy-700 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Exit Distance</label>
              <input
                type="number"
                value={priorityCfg.exit_distance_weight ?? 10}
                onChange={(e) => setPriorityCfg({ ...priorityCfg, exit_distance_weight: Number(e.target.value) })}
                className="w-full px-2.5 py-1.5 rounded bg-navy-950 border border-navy-700 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Crowd Density</label>
              <input
                type="number"
                value={priorityCfg.crowd_density_weight ?? 15}
                onChange={(e) => setPriorityCfg({ ...priorityCfg, crowd_density_weight: Number(e.target.value) })}
                className="w-full px-2.5 py-1.5 rounded bg-navy-950 border border-navy-700 text-xs text-white"
              />
            </div>
          </div>
          <div className="pt-2 border-t border-navy-800 space-y-2 text-xs text-slate-300">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={!!notifPrefs.critical_banner}
                onChange={(e) => {
                  const next = { ...notifPrefs, critical_banner: e.target.checked };
                  setNotifPrefs(next);
                  saveConfig('notification_preferences', next);
                }}
              />
              Enable Critical Emergency Top Banner
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={!!sensorCfg.anomaly_auto_alert}
                onChange={(e) => {
                  const next = { ...sensorCfg, anomaly_auto_alert: e.target.checked };
                  setSensorCfg(next);
                  saveConfig('sensor_settings', next);
                }}
              />
              Auto-Alert on IoT Sensor Threshold Breach
            </label>
          </div>
        </div>
      </div>

      {/* User Role Management & Audit Logs */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-navy-900 border border-navy-700 rounded-2xl p-5">
          <h2 className="text-base font-semibold text-white flex items-center gap-2 mb-3">
            <Users className="w-4 h-4 text-emerald-400" /> User Access & Roles
          </h2>
          <div className="space-y-2 text-xs">
            {usersList.map((u) => (
              <div key={u.id} className="p-3 rounded-xl bg-navy-950 border border-navy-800 flex items-center justify-between">
                <div>
                  <div className="font-semibold text-white">{u.full_name}</div>
                  <div className="text-slate-400">{u.email}</div>
                </div>
                <select
                  disabled={user?.role !== 'admin'}
                  value={u.role}
                  onChange={async (e) => {
                    await api.updateUserRole(u.id, e.target.value);
                    const updated = await api.listUsers();
                    setUsersList(updated);
                  }}
                  className="bg-navy-900 border border-navy-700 rounded px-2 py-1 text-xs text-white"
                >
                  <option value="admin">admin</option>
                  <option value="coordinator">coordinator</option>
                  <option value="responder">responder</option>
                  <option value="viewer">viewer</option>
                </select>
              </div>
            ))}
            {usersList.length === 0 && (
              <div className="text-slate-500">Sign in as Admin or Coordinator to inspect user accounts.</div>
            )}
          </div>
        </div>

        <div className="bg-navy-900 border border-navy-700 rounded-2xl p-5">
          <h2 className="text-base font-semibold text-white flex items-center gap-2 mb-3">
            <Shield className="w-4 h-4 text-amber-400" /> System Audit Logs
          </h2>
          <div className="space-y-2 max-h-64 overflow-y-auto text-xs">
            {auditLogs.map((l) => (
              <div key={l.id} className="p-2.5 rounded-lg bg-navy-950 border border-navy-800 flex justify-between">
                <div>
                  <span className="font-bold text-blue-300">{l.action}</span>{' '}
                  <span className="text-slate-400">on {l.resource_type} #{l.resource_id}</span>
                </div>
                <span className="text-slate-500">{new Date(l.created_at).toLocaleTimeString()}</span>
              </div>
            ))}
            {auditLogs.length === 0 && <div className="text-slate-500">No audit entries recorded yet.</div>}
          </div>
        </div>
      </div>
    </div>
  );
};
