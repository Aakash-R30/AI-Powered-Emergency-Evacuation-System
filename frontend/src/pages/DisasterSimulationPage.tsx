import React, { useEffect, useState } from 'react';
import { AlertTriangle, Flame, Pause, Play, RotateCcw, StepForward, Trash2 } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { GridMap } from '../components/GridMap';

export const DisasterSimulationPage: React.FC = () => {
  const { buildingDetail, selectedBuildingId, refreshAll } = useApp();
  const [floorIdx, setFloorIdx] = useState(0);
  const [hazardType, setHazardType] = useState('fire');
  const [severity, setSeverity] = useState('high');
  const [intensity, setIntensity] = useState(0.75);
  const [spreadRadius, setSpreadRadius] = useState(2.2);
  const [propRate, setPropRate] = useState(0.4);
  const [originRow, setOriginRow] = useState(5);
  const [originCol, setOriginCol] = useState(10);
  const [simSpeed, setSimSpeed] = useState(1.0);
  const [running, setRunning] = useState(false);
  const [msg, setMsg] = useState('');

  useEffect(() => {
    if (!running) return;
    const intervalMs = Math.max(450, Math.round(1400 / simSpeed));
    const t = setInterval(async () => {
      try {
        await api.simulateHazards(selectedBuildingId, 1, simSpeed);
        await refreshAll();
      } catch {
        setRunning(false);
      }
    }, intervalMs);
    return () => clearInterval(t);
  }, [running, simSpeed, selectedBuildingId, refreshAll]);

  if (!buildingDetail) return <div className="p-6 text-slate-400">Loading simulation engine...</div>;
  const activeFloor = buildingDetail.floors[floorIdx] || buildingDetail.floors[0];

  const handlePlaceHazard = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg('');
    try {
      const res = await api.createHazard({
        building_id: selectedBuildingId,
        floor_id: activeFloor.id,
        hazard_type: hazardType,
        severity,
        intensity,
        spread_radius: spreadRadius,
        propagation_rate: propRate,
        origin_row: originRow,
        origin_col: originCol,
        is_simulated: true,
      });
      await refreshAll();
      setMsg(`Simulated ${hazardType.replace('_', ' ')} triggered! ${res.rerouted} occupant route(s) dynamically recalculated.`);
    } catch (err: any) {
      setMsg(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Flame className="w-6 h-6 text-red-400" /> Dynamic Disaster & Hazard Simulation
          </h1>
          <p className="text-sm text-slate-400">
            Inject single or simultaneous disasters and observe dynamic hazard propagation and automated route recalculation.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={simSpeed}
            onChange={(e) => setSimSpeed(Number(e.target.value))}
            className="bg-navy-900 border border-navy-700 rounded-lg px-2.5 py-2 text-xs text-white"
          >
            <option value={0.5}>0.5x Speed</option>
            <option value={1}>1.0x Speed</option>
            <option value={2}>2.0x Speed</option>
            <option value={4}>4.0x Speed</option>
          </select>

          <button
            onClick={() => setRunning(!running)}
            className={`px-3.5 py-2 rounded-lg text-xs font-semibold text-white flex items-center gap-1.5 ${
              running ? 'bg-orange-600 hover:bg-orange-500' : 'bg-red-600 hover:bg-red-500'
            }`}
          >
            {running ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            {running ? 'Pause Spread' : 'Start Propagation'}
          </button>

          <button
            onClick={async () => {
              await api.simulateHazards(selectedBuildingId, 1, simSpeed);
              await refreshAll();
            }}
            className="px-3 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold flex items-center gap-1.5"
          >
            <StepForward className="w-3.5 h-3.5" /> Step Hazard
          </button>

          <button
            onClick={async () => {
              setRunning(false);
              await api.resetEvacuation(selectedBuildingId);
              await refreshAll();
            }}
            className="px-3 py-2 rounded-lg bg-navy-800 border border-navy-600 text-slate-200 text-xs font-semibold flex items-center gap-1.5"
          >
            <RotateCcw className="w-3.5 h-3.5" /> Reset
          </button>
        </div>
      </div>

      {/* Explicit simulation notice */}
      <div className="p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center gap-3 text-xs text-amber-200">
        <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
        <span>
          <strong>Simulation Notice:</strong> Spatial spread patterns shown here are experimental mathematical simulations for training and planning—clearly separated from real physical sensor telemetry and not a validated CFD/fire physics model.
        </span>
      </div>

      {msg && <div className="p-3 rounded-xl bg-navy-800 border border-navy-600 text-xs text-emerald-300">{msg}</div>}

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex gap-2">
              {buildingDetail.floors.map((f, idx) => (
                <button
                  key={f.id}
                  onClick={() => setFloorIdx(idx)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border ${
                    idx === floorIdx ? 'bg-blue-600 border-blue-500 text-white' : 'bg-navy-900 border-navy-700 text-slate-300'
                  }`}
                >
                  {f.name}
                </button>
              ))}
            </div>
            <span className="text-xs text-slate-400">Tip: Click any cell on the map to set hazard origin ({originRow}, {originCol})</span>
          </div>

          {activeFloor && (
            <GridMap
              building={buildingDetail}
              floor={activeFloor}
              cellSize={26}
              onCellClick={(r, c) => {
                setOriginRow(r);
                setOriginCol(c);
              }}
            />
          )}
        </div>

        <div className="space-y-6">
          <form onSubmit={handlePlaceHazard} className="bg-navy-900 border border-navy-700 rounded-2xl p-5 space-y-4">
            <h2 className="text-base font-semibold text-white">Trigger Disaster / Multi-Hazard</h2>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Disaster Type</label>
              <select
                value={hazardType}
                onChange={(e) => setHazardType(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-navy-950 border border-navy-700 text-sm text-white"
              >
                <option value="fire">Fire Outbreak</option>
                <option value="flood">Flood Water Surge</option>
                <option value="earthquake">Earthquake Damage</option>
                <option value="gas_leakage">Gas Leakage</option>
                <option value="chemical_spill">Chemical Spill</option>
                <option value="blackout">Electrical Blackout (Disables Elevators)</option>
              </select>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-slate-400 mb-1">Severity</label>
                <select
                  value={severity}
                  onChange={(e) => setSeverity(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white"
                >
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                  <option value="critical">Critical</option>
                </select>
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Intensity ({intensity})</label>
                <input
                  type="range"
                  min={0.2}
                  max={1.0}
                  step={0.05}
                  value={intensity}
                  onChange={(e) => setIntensity(Number(e.target.value))}
                  className="w-full accent-red-500 mt-2"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-slate-400 mb-1">Initial Radius</label>
                <input
                  type="number"
                  step={0.5}
                  min={1}
                  max={12}
                  value={spreadRadius}
                  onChange={(e) => setSpreadRadius(Number(e.target.value))}
                  className="w-full px-3 py-1.5 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Spread Rate</label>
                <input
                  type="number"
                  step={0.1}
                  min={0.1}
                  max={2.0}
                  value={propRate}
                  onChange={(e) => setPropRate(Number(e.target.value))}
                  className="w-full px-3 py-1.5 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-slate-400 mb-1">Origin Row</label>
                <input
                  type="number"
                  min={0}
                  value={originRow}
                  onChange={(e) => setOriginRow(Number(e.target.value))}
                  className="w-full px-3 py-1.5 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Origin Col</label>
                <input
                  type="number"
                  min={0}
                  value={originCol}
                  onChange={(e) => setOriginCol(Number(e.target.value))}
                  className="w-full px-3 py-1.5 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white"
                />
              </div>
            </div>

            <button
              type="submit"
              className="w-full py-2.5 rounded-xl bg-red-600 hover:bg-red-500 text-white text-sm font-semibold transition"
            >
              Inject Hazard & Reroute
            </button>
          </form>

          {/* Active Hazards List */}
          <div className="bg-navy-900 border border-navy-700 rounded-2xl p-5 space-y-3">
            <h2 className="text-base font-semibold text-white">Active Hazards ({buildingDetail.hazards.length})</h2>
            <div className="space-y-2 max-h-64 overflow-y-auto">
              {buildingDetail.hazards.map((h) => (
                <div key={h.id} className="p-3 rounded-xl bg-navy-950 border border-red-500/30 flex items-center justify-between text-xs">
                  <div>
                    <div className="font-semibold text-white capitalize flex items-center gap-2">
                      {h.hazard_type.replace('_', ' ')}
                      <span className="px-1.5 py-0.5 rounded bg-red-500/20 text-red-300 text-[10px] uppercase">{h.severity}</span>
                    </div>
                    <div className="text-slate-400 mt-0.5">
                      Origin ({h.origin_row},{h.origin_col}) · Radius {h.spread_radius.toFixed(1)} · Risk {h.risk_score}
                    </div>
                    <div className="text-[10px] text-amber-300/80">
                      {h.is_simulated ? 'Simulated Prediction' : 'Live Sensor Event'}
                    </div>
                  </div>
                  <button
                    onClick={async () => {
                      await api.deleteHazard(h.id);
                      await refreshAll();
                    }}
                    title="Clear Hazard"
                    className="p-1.5 rounded-lg text-slate-400 hover:text-red-400 hover:bg-navy-800"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
              {buildingDetail.hazards.length === 0 && (
                <div className="text-xs text-slate-500">No active hazards on this building.</div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
