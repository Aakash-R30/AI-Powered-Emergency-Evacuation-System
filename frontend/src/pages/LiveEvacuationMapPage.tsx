import React, { useEffect, useState } from 'react';
import {
  History,
  Layers,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  StepForward,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { GridMap } from '../components/GridMap';
import { PersonInfo } from '../types';

export const LiveEvacuationMapPage: React.FC = () => {
  const { buildingDetail, selectedBuildingId, refreshAll, algorithm, setAlgorithm } = useApp();
  const [floorIdx, setFloorIdx] = useState(0);
  const [showHeatmap, setShowHeatmap] = useState(true);
  const [showPrimary, setShowPrimary] = useState(true);
  const [showAlt, setShowAlt] = useState(true);
  const [showCrowd, setShowCrowd] = useState(true);
  const [showSensors, setShowSensors] = useState(true);
  const [selectedPerson, setSelectedPerson] = useState<PersonInfo | null>(null);
  const [autoPlay, setAutoPlay] = useState(false);

  // Simulation Replay state
  const [replayMode, setReplayMode] = useState(false);
  const [snapshots, setSnapshots] = useState<any[]>([]);
  const [replayIdx, setReplayIdx] = useState(0);

  useEffect(() => {
    if (!autoPlay) return;
    const timer = setInterval(async () => {
      try {
        const res = await api.stepEvacuation(selectedBuildingId, 1, 1.0, true);
        await refreshAll();
        if (res.status === 'completed') setAutoPlay(false);
      } catch {
        setAutoPlay(false);
      }
    }, 1200);
    return () => clearInterval(timer);
  }, [autoPlay, selectedBuildingId, refreshAll]);

  if (!buildingDetail) return <div className="p-6 text-slate-400">Loading evacuation map...</div>;
  const activeFloor = buildingDetail.floors[floorIdx] || buildingDetail.floors[0];

  const handleAlgorithmChange = async (algo: 'bfs' | 'dijkstra' | 'astar') => {
    setAlgorithm(algo);
    await api.calculateRoutes(selectedBuildingId, algo);
    await refreshAll();
  };

  const toggleReplay = async () => {
    if (!replayMode) {
      const data = await api.getReplay(selectedBuildingId);
      setSnapshots(data.snapshots || []);
      setReplayIdx(0);
      setReplayMode(true);
    } else {
      setReplayMode(false);
    }
  };

  const activeSnap = replayMode && snapshots[replayIdx] ? snapshots[replayIdx].snapshot : null;
  const replayHazardCells = activeSnap
    ? (activeSnap.hazards || []).flatMap((h: any) =>
        (h.affected_cells || []).map((c: any) => ({ ...c, floor_id: h.floor_id }))
      )
    : undefined;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Live Multi-Floor Evacuation Map</h1>
          <p className="text-sm text-slate-400">
            Interactive pathfinding visualization with dynamic rerouting, alternative routes, and replay.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="bg-navy-900 border border-navy-700 rounded-lg p-1 flex gap-1">
            {(['bfs', 'dijkstra', 'astar'] as const).map((a) => (
              <button
                key={a}
                onClick={() => handleAlgorithmChange(a)}
                className={`px-3 py-1 rounded text-xs font-bold uppercase transition ${
                  algorithm === a ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-white'
                }`}
              >
                {a === 'astar' ? 'A*' : a}
              </button>
            ))}
          </div>

          <button
            onClick={() => setAutoPlay(!autoPlay)}
            className={`px-3.5 py-2 rounded-lg text-xs font-semibold flex items-center gap-1.5 text-white ${
              autoPlay ? 'bg-orange-600 hover:bg-orange-500' : 'bg-emerald-600 hover:bg-emerald-500'
            }`}
          >
            {autoPlay ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            {autoPlay ? 'Pause Crowd' : 'Animate Crowd'}
          </button>

          <button
            onClick={async () => {
              await api.stepEvacuation(selectedBuildingId, 1, 1.0, true);
              await refreshAll();
            }}
            className="px-3 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold flex items-center gap-1.5"
          >
            <StepForward className="w-3.5 h-3.5" /> Step
          </button>

          <button
            onClick={async () => {
              await api.calculateRoutes(selectedBuildingId, algorithm);
              await refreshAll();
            }}
            className="px-3 py-2 rounded-lg bg-navy-800 hover:bg-navy-700 border border-navy-600 text-white text-xs font-semibold flex items-center gap-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Reroute
          </button>

          <button
            onClick={toggleReplay}
            className={`px-3 py-2 rounded-lg border text-xs font-semibold flex items-center gap-1.5 ${
              replayMode
                ? 'bg-purple-600 border-purple-400 text-white'
                : 'bg-navy-800 border-navy-600 text-slate-200'
            }`}
          >
            <History className="w-3.5 h-3.5" /> {replayMode ? 'Exit Replay' : 'Replay'}
          </button>
        </div>
      </div>

      {/* Floor tabs + Layers */}
      <div className="flex flex-wrap items-center justify-between gap-4 bg-navy-900 border border-navy-700/80 rounded-xl px-4 py-3">
        <div className="flex items-center gap-2">
          {buildingDetail.floors.map((f, idx) => (
            <button
              key={f.id}
              onClick={() => setFloorIdx(idx)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold border ${
                idx === floorIdx
                  ? 'bg-blue-600 border-blue-500 text-white'
                  : 'bg-navy-950 border-navy-700 text-slate-300'
              }`}
            >
              {f.name}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300">
          <span className="flex items-center gap-1 text-slate-400 font-semibold">
            <Layers className="w-3.5 h-3.5" /> Layers:
          </span>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showHeatmap} onChange={(e) => setShowHeatmap(e.target.checked)} />
            Hazard Heatmap
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showPrimary} onChange={(e) => setShowPrimary(e.target.checked)} />
            Primary Routes
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showAlt} onChange={(e) => setShowAlt(e.target.checked)} />
            Alternative Routes
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showCrowd} onChange={(e) => setShowCrowd(e.target.checked)} />
            Crowd Density
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showSensors} onChange={(e) => setShowSensors(e.target.checked)} />
            Sensors
          </label>
        </div>
      </div>

      {replayMode && (
        <div className="bg-purple-950/50 border border-purple-500/40 rounded-xl p-4 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="text-xs text-purple-200">
            <span className="font-bold">Simulation Replay Mode:</span>{' '}
            {snapshots.length > 0
              ? `Tick ${snapshots[replayIdx]?.tick} — Evacuated: ${activeSnap?.evacuated} | Remaining: ${activeSnap?.remaining}`
              : 'No recorded simulation steps yet. Run Step/Animate first.'}
          </div>
          {snapshots.length > 0 && (
            <input
              type="range"
              min={0}
              max={snapshots.length - 1}
              value={replayIdx}
              onChange={(e) => setReplayIdx(Number(e.target.value))}
              className="w-64 accent-purple-500"
            />
          )}
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-4 gap-6">
        <div className="xl:col-span-3">
          {activeFloor && (
            <GridMap
              building={buildingDetail}
              floor={activeFloor}
              showHeatmap={showHeatmap}
              showPrimaryRoutes={showPrimary}
              showAlternativeRoutes={showAlt}
              showCrowdDensity={showCrowd}
              showSensors={showSensors}
              selectedPersonId={selectedPerson?.id ?? null}
              onPersonClick={(p) => setSelectedPerson(selectedPerson?.id === p.id ? null : p)}
              cellSize={28}
              replayPeople={activeSnap?.people}
              replayHazardCells={replayHazardCells}
            />
          )}

          {/* Map Legend */}
          <div className="mt-3 flex flex-wrap gap-4 text-[11px] text-slate-400">
            <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-slate-700 inline-block" /> Wall / Blocked</span>
            <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-emerald-500/60 inline-block" /> Exit (EX)</span>
            <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-indigo-500/60 inline-block" /> Stairs (ST)</span>
            <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-cyan-500/60 inline-block" /> Elevator (EL)</span>
            <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-red-600/80 inline-block" /> Critical Hazard</span>
            <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-full bg-pink-500 inline-block" /> Tier 1 Priority</span>
            <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-full bg-orange-500 inline-block" /> Tier 2 Priority</span>
            <span className="flex items-center gap-1.5"><span className="w-4 h-0.5 bg-emerald-400 inline-block" /> Primary Route</span>
            <span className="flex items-center gap-1.5"><span className="w-4 h-0.5 bg-amber-400 inline-block" /> Alternative Route</span>
          </div>
        </div>

        {/* Route Inspector */}
        <div className="bg-navy-900 border border-navy-700 rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-white">Route Inspector</h2>
            {selectedPerson && (
              <button onClick={() => setSelectedPerson(null)} className="text-xs text-blue-400 hover:underline">
                Show All
              </button>
            )}
          </div>

          {selectedPerson ? (
            <div className="space-y-3 text-xs">
              <div className="p-3 rounded-xl bg-navy-950 border border-navy-800">
                <div className="font-bold text-white text-sm">{selectedPerson.name}</div>
                <div className="text-slate-400 mt-0.5">
                  {selectedPerson.person_code} · {selectedPerson.mobility_category} · Tier {selectedPerson.priority_tier}
                </div>
                <div className="text-slate-400 mt-1">Notes: {selectedPerson.medical_notes || 'None'}</div>
              </div>
              {selectedPerson.route ? (
                <div className="space-y-2 p-3 rounded-xl bg-navy-950 border border-navy-800">
                  <div className="flex justify-between"><span className="text-slate-400">Algorithm:</span><span className="font-bold text-cyan-300 uppercase">{selectedPerson.route.algorithm}</span></div>
                  <div className="flex justify-between"><span className="text-slate-400">Distance:</span><span className="text-white">{selectedPerson.route.distance} cells</span></div>
                  <div className="flex justify-between"><span className="text-slate-400">Est. Time:</span><span className="text-white">{selectedPerson.route.estimated_time} s</span></div>
                  <div className="flex justify-between"><span className="text-slate-400">Total Risk Score:</span><span className="text-amber-300">{selectedPerson.route.total_risk}</span></div>
                  <div className="flex justify-between"><span className="text-slate-400">Nodes Explored:</span><span className="text-white">{selectedPerson.route.nodes_explored}</span></div>
                  <div className="flex justify-between"><span className="text-slate-400">Compute Time:</span><span className="text-emerald-300">{selectedPerson.route.execution_time_ms} ms</span></div>
                  <div className="flex justify-between"><span className="text-slate-400">Alternative Route:</span><span className="text-white">{selectedPerson.route.alternative_path ? 'Available' : 'N/A'}</span></div>
                </div>
              ) : (
                <div className="p-3 rounded-xl bg-red-500/15 border border-red-500/30 text-red-300">
                  No active route computed.
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-2 max-h-[420px] overflow-y-auto">
              <div className="text-xs text-slate-400 mb-2">Click any occupant pin on the grid or select below to isolate their route:</div>
              {buildingDetail.people
                .filter((p) => p.evacuation_status !== 'evacuated')
                .map((p) => (
                  <button
                    key={p.id}
                    onClick={() => setSelectedPerson(p)}
                    className="w-full text-left p-2.5 rounded-lg bg-navy-950 hover:bg-navy-800 border border-navy-800 text-xs flex items-center justify-between"
                  >
                    <div>
                      <div className="font-semibold text-white">{p.name}</div>
                      <div className="text-[11px] text-slate-400">T{p.priority_tier} · {p.mobility_category}</div>
                    </div>
                    <span className="text-[11px] text-emerald-400 font-mono">
                      {p.route ? `${p.route.distance}m` : 'No route'}
                    </span>
                  </button>
                ))}
            </div>
          )}

          <button
            onClick={async () => {
              await api.resetEvacuation(selectedBuildingId);
              await refreshAll();
            }}
            className="w-full py-2 rounded-lg bg-navy-800 hover:bg-navy-700 border border-navy-600 text-xs font-semibold text-slate-200 flex items-center justify-center gap-1.5"
          >
            <RotateCcw className="w-3.5 h-3.5" /> Reset Positions
          </button>
        </div>
      </div>
    </div>
  );
};
