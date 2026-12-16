import React from 'react';
import {
  BuildingDetail,
  ExitInfo,
  FloorData,
  GridCell,
  HazardInfo,
  PersonInfo,
  SensorInfo,
} from '../types';

interface GridMapProps {
  building: BuildingDetail;
  floor: FloorData;
  showHeatmap?: boolean;
  showPrimaryRoutes?: boolean;
  showAlternativeRoutes?: boolean;
  showCrowdDensity?: boolean;
  showSensors?: boolean;
  selectedPersonId?: number | null;
  onCellClick?: (row: number, col: number, cell: GridCell) => void;
  onPersonClick?: (person: PersonInfo) => void;
  cellSize?: number;
  replayPeople?: { id: number; floor_id: number; row: number; col: number; status: string; priority_tier: number; name: string }[];
  replayHazardCells?: { row: number; col: number; intensity: number; floor_id: number }[];
}

export const GridMap: React.FC<GridMapProps> = ({
  building,
  floor,
  showHeatmap = true,
  showPrimaryRoutes = true,
  showAlternativeRoutes = false,
  showCrowdDensity = true,
  showSensors = true,
  selectedPersonId = null,
  onCellClick,
  onPersonClick,
  cellSize = 26,
  replayPeople,
  replayHazardCells,
}) => {
  const rows = floor.rows;
  const cols = floor.cols;
  const width = cols * cellSize;
  const height = rows * cellSize;

  const cellMap = new Map<string, GridCell>();
  floor.cells.forEach((c) => cellMap.set(`${c.row}-${c.col}`, c));

  // Build hazard overlay lookup
  const hazardHeat = new Map<string, number>();
  if (replayHazardCells) {
    replayHazardCells
      .filter((h) => h.floor_id === floor.id)
      .forEach((h) => {
        const key = `${h.row}-${h.col}`;
        hazardHeat.set(key, Math.max(hazardHeat.get(key) || 0, h.intensity));
      });
  } else {
    building.hazards
      .filter((h: HazardInfo) => h.floor_id === floor.id && h.is_active)
      .forEach((h) => {
        (h.affected_cells || []).forEach((ac) => {
          const key = `${ac.row}-${ac.col}`;
          hazardHeat.set(key, Math.max(hazardHeat.get(key) || 0, ac.intensity));
        });
      });
  }

  const floorExits = building.exits.filter((e: ExitInfo) => e.floor_id === floor.id);
  const floorSensors = building.sensors.filter((s: SensorInfo) => s.floor_id === floor.id);

  const activePeople = replayPeople
    ? replayPeople.filter((p) => p.floor_id === floor.id && p.status !== 'evacuated')
    : building.people.filter((p) => p.floor_id === floor.id && p.evacuation_status !== 'evacuated');

  const getCellStyle = (cell: GridCell, heat: number) => {
    if (cell.cell_type === 'wall') return 'bg-slate-700 border-slate-600';
    if (cell.cell_type === 'obstacle') return 'bg-amber-950/90 border-amber-700/70';
    if (cell.cell_type === 'exit') {
      return cell.is_blocked
        ? 'bg-red-900/80 border-red-500'
        : 'bg-emerald-600/35 border-emerald-400';
    }
    if (cell.cell_type === 'stairs') return 'bg-indigo-600/35 border-indigo-400';
    if (cell.cell_type === 'elevator') return 'bg-cyan-600/35 border-cyan-400';
    if (showHeatmap && heat > 0) {
      if (heat >= 0.8 || cell.is_blocked) return 'bg-red-600/75 border-red-400';
      if (heat >= 0.5) return 'bg-orange-500/55 border-orange-400/70';
      return 'bg-amber-500/30 border-amber-500/40';
    }
    if (cell.is_blocked) return 'bg-red-800/70 border-red-500';
    return 'bg-navy-900/90 border-navy-800/80 hover:bg-navy-800';
  };

  const tierColor = (tier: number) => {
    if (tier === 1) return '#ec4899'; // Priority 1: disabled/wheelchair/injured
    if (tier === 2) return '#f97316'; // Priority 2: elderly/child
    if (tier === 3) return '#eab308'; // Priority 3: women
    return '#38bdf8'; // Priority 4: standard
  };

  const renderRoutePolyline = (steps: { floor_id: number; row: number; col: number }[], color: string, dashed = false) => {
    const floorSegments: string[] = [];
    let currentPts: string[] = [];
    for (const s of steps) {
      if (s.floor_id === floor.id) {
        currentPts.push(`${s.col * cellSize + cellSize / 2},${s.row * cellSize + cellSize / 2}`);
      } else if (currentPts.length > 0) {
        floorSegments.push(currentPts.join(' '));
        currentPts = [];
      }
    }
    if (currentPts.length > 0) floorSegments.push(currentPts.join(' '));

    return floorSegments.map((pts, idx) => (
      <polyline
        key={`${color}-${idx}`}
        points={pts}
        fill="none"
        stroke={color}
        strokeWidth={dashed ? 2 : 3}
        strokeDasharray={dashed ? '4 4' : '6 3'}
        strokeLinecap="round"
        strokeLinejoin="round"
        opacity={0.9}
      />
    ));
  };

  return (
    <div className="overflow-auto rounded-xl border border-navy-700 bg-navy-950 p-3">
      <div className="relative inline-block select-none" style={{ width, height }}>
        {/* Grid cells */}
        <div
          className="grid"
          style={{
            gridTemplateColumns: `repeat(${cols}, ${cellSize}px)`,
            gridTemplateRows: `repeat(${rows}, ${cellSize}px)`,
          }}
        >
          {Array.from({ length: rows }).map((_, r) =>
            Array.from({ length: cols }).map((__, c) => {
              const cell = cellMap.get(`${r}-${c}`) || {
                row: r,
                col: c,
                cell_type: 'walkable' as const,
                risk_score: 0,
                crowd_count: 0,
                is_blocked: false,
              };
              const heat = hazardHeat.get(`${r}-${c}`) || 0;
              return (
                <div
                  key={`${r}-${c}`}
                  onClick={() => onCellClick?.(r, c, cell)}
                  title={`(${r},${c}) ${cell.cell_type.toUpperCase()} | Risk: ${cell.risk_score} | Crowd: ${cell.crowd_count}`}
                  className={`border text-[9px] flex items-center justify-center relative transition-colors ${
                    onCellClick ? 'cursor-pointer' : ''
                  } ${getCellStyle(cell, heat)}`}
                  style={{ width: cellSize, height: cellSize }}
                >
                  {cell.cell_type === 'exit' && (
                    <span className="font-bold text-[9px] text-emerald-200">EX</span>
                  )}
                  {cell.cell_type === 'stairs' && (
                    <span className="font-bold text-[9px] text-indigo-200">ST</span>
                  )}
                  {cell.cell_type === 'elevator' && (
                    <span className="font-bold text-[9px] text-cyan-200">EL</span>
                  )}
                  {showCrowdDensity && cell.crowd_count > 1 && (
                    <span className="absolute -top-1 -right-1 bg-amber-500 text-navy-950 font-bold text-[8px] rounded-full w-3.5 h-3.5 flex items-center justify-center">
                      {cell.crowd_count}
                    </span>
                  )}
                </div>
              );
            })
          )}
        </div>

        {/* SVG overlay for routes, sensors, exits & occupants */}
        {!replayPeople && (
          <svg
            className="absolute inset-0 pointer-events-none"
            width={width}
            height={height}
          >
            {building.people
              .filter((p) => p.evacuation_status !== 'evacuated')
              .filter((p) => !selectedPersonId || p.id === selectedPersonId)
              .map((p) => (
                <g key={`rt-${p.id}`}>
                  {showAlternativeRoutes &&
                    p.route?.alternative_path &&
                    renderRoutePolyline(p.route.alternative_path, '#f59e0b', true)}
                  {showPrimaryRoutes &&
                    p.route?.path &&
                    renderRoutePolyline(
                      p.route.path,
                      p.id === selectedPersonId ? '#22d3ee' : '#10b981',
                      false
                    )}
                </g>
              ))}
          </svg>
        )}

        {/* Sensor Pins */}
        {showSensors &&
          floorSensors.map((s) => (
            <div
              key={`sns-${s.id}`}
              title={`${s.sensor_code} (${s.sensor_type}): ${s.last_reading} ${s.unit}`}
              style={{
                left: s.col * cellSize + cellSize - 8,
                top: s.row * cellSize + 1,
              }}
              className={`absolute w-2.5 h-2.5 rounded-full border border-navy-950 pointer-events-none ${
                s.status === 'alert' ? 'bg-red-500 animate-ping' : 'bg-blue-400'
              }`}
            />
          ))}

        {/* Occupant Pins */}
        {activePeople.map((p: any) => {
          const isSelected = p.id === selectedPersonId;
          return (
            <button
              key={`occ-${p.id}`}
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                if (!replayPeople) onPersonClick?.(p as PersonInfo);
              }}
              title={`${p.name} | Tier ${p.priority_tier} | ${p.evacuation_status || p.status}`}
              style={{
                left: p.col * cellSize + cellSize / 2 - 8,
                top: p.row * cellSize + cellSize / 2 - 8,
                backgroundColor: tierColor(p.priority_tier),
              }}
              className={`absolute w-4 h-4 rounded-full border-2 flex items-center justify-center text-[8px] font-bold text-navy-950 shadow transition-transform ${
                isSelected ? 'border-white scale-125 ring-2 ring-cyan-400 z-10' : 'border-navy-950 hover:scale-110'
              }`}
            >
              {p.priority_tier}
            </button>
          );
        })}

        {/* Exit Status Labels */}
        {floorExits.map((ex) => (
          <div
            key={`exlbl-${ex.id}`}
            style={{
              left: ex.col * cellSize,
              top: ex.row * cellSize + cellSize - 2,
            }}
            className="absolute pointer-events-none text-[8px] font-semibold px-1 rounded bg-navy-950/90 text-emerald-300 border border-emerald-500/40 whitespace-nowrap"
          >
            {ex.name} ({ex.current_load}/{ex.capacity})
          </div>
        ))}
      </div>
    </div>
  );
};
