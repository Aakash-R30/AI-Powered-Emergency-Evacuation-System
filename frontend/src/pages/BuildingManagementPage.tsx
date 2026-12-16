import React, { useState } from 'react';
import { Building2, DoorOpen, Plus, Radio, UserPlus } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { GridMap } from '../components/GridMap';

type BrushType = 'wall' | 'obstacle' | 'walkable' | 'exit' | 'stairs' | 'elevator' | 'place_person' | 'place_sensor';

export const BuildingManagementPage: React.FC = () => {
  const { buildingDetail, selectedBuildingId, setSelectedBuildingId, refreshAll } = useApp();
  const [floorIdx, setFloorIdx] = useState(0);
  const [brush, setBrush] = useState<BrushType>('wall');
  const [statusMsg, setStatusMsg] = useState('');

  // New building form
  const [bName, setBName] = useState('');
  const [bType, setBType] = useState('hospital');
  const [bRows, setBRows] = useState(14);
  const [bCols, setBCols] = useState(18);
  const [bFloors, setBFloors] = useState(2);

  // Person placement settings
  const [pName, setPName] = useState('New Occupant');
  const [pCat, setPCat] = useState('standard');
  const [pAssist, setPAssist] = useState(false);

  // Sensor placement settings
  const [sType, setSType] = useState('smoke');
  const [sThresh, setSThresh] = useState(15);

  if (!buildingDetail) return <div className="p-6 text-slate-400">Loading building studio...</div>;
  const activeFloor = buildingDetail.floors[floorIdx] || buildingDetail.floors[0];

  const handleCreateBuilding = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const created = await api.createBuilding({
        name: bName,
        building_type: bType,
        grid_rows: bRows,
        grid_cols: bCols,
        num_floors: bFloors,
      });
      setBName('');
      await refreshAll();
      setSelectedBuildingId(created.id);
      setFloorIdx(0);
      setStatusMsg(`Created building "${created.name}" with ${created.num_floors} floor(s).`);
    } catch (err: any) {
      setStatusMsg(err.message);
    }
  };

  const handleCellClick = async (row: number, col: number) => {
    if (!activeFloor) return;
    try {
      if (brush === 'place_person') {
        await api.createPerson({
          building_id: selectedBuildingId,
          floor_id: activeFloor.id,
          name: pName || `Occupant (${row},${col})`,
          mobility_category: pCat,
          assistance_required: pAssist,
          row,
          col,
        });
        setStatusMsg(`Placed ${pName} (${pCat}) at (${row},${col}).`);
      } else if (brush === 'place_sensor') {
        await api.createSensor({
          building_id: selectedBuildingId,
          floor_id: activeFloor.id,
          sensor_type: sType,
          row,
          col,
          unit: sType === 'temperature' ? '°C' : sType === 'water_level' ? 'cm' : 'ppm',
          threshold: sThresh,
        });
        setStatusMsg(`Placed ${sType} sensor at (${row},${col}).`);
      } else {
        const nextFloor =
          buildingDetail.floors.find((f) => f.floor_number === activeFloor.floor_number + 1)?.floor_number ||
          buildingDetail.floors.find((f) => f.floor_number === activeFloor.floor_number - 1)?.floor_number ||
          null;
        await api.updateFloorGrid(activeFloor.id, [
          {
            row,
            col,
            cell_type: brush,
            connector_target_floor: brush === 'stairs' || brush === 'elevator' ? nextFloor : null,
          },
        ]);
        setStatusMsg(`Updated cell (${row},${col}) -> ${brush.toUpperCase()}.`);
      }
      await refreshAll();
    } catch (err: any) {
      setStatusMsg(err.message);
    }
  };

  const handleToggleExit = async (exitId: number, currentBlocked: boolean) => {
    try {
      await api.updateExit(exitId, { is_blocked: !currentBlocked });
      await refreshAll();
      setStatusMsg(`Exit status toggled & routes recalculated.`);
    } catch (err: any) {
      setStatusMsg(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Building2 className="w-6 h-6 text-blue-400" /> Building & Floor-Plan Studio
          </h1>
          <p className="text-sm text-slate-400">Create multi-floor facilities, paint walls/exits/stairs/elevators, and place occupants or sensors.</p>
        </div>
        {statusMsg && <div className="px-3 py-1.5 rounded-lg bg-blue-500/15 border border-blue-500/30 text-xs text-blue-200">{statusMsg}</div>}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        {/* Left: Interactive Floor Grid Painter */}
        <div className="xl:col-span-2 bg-navy-900 border border-navy-700 rounded-2xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              {buildingDetail.floors.map((f, i) => (
                <button
                  key={f.id}
                  onClick={() => setFloorIdx(i)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border ${
                    i === floorIdx ? 'bg-blue-600 border-blue-500 text-white' : 'bg-navy-800 border-navy-700 text-slate-300'
                  }`}
                >
                  {f.name}
                </button>
              ))}
              <button
                onClick={async () => {
                  const nextNum = buildingDetail.floors.length + 1;
                  await api.addFloor(selectedBuildingId, {
                    floor_number: nextNum,
                    name: `Floor ${nextNum}`,
                    rows: buildingDetail.grid_rows,
                    cols: buildingDetail.grid_cols,
                  });
                  await refreshAll();
                }}
                className="px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-navy-800 border border-navy-600 text-emerald-300 hover:bg-navy-700 flex items-center gap-1"
              >
                <Plus className="w-3.5 h-3.5" /> Floor
              </button>
            </div>
          </div>

          {/* Paint Palette */}
          <div className="flex flex-wrap gap-2">
            {(
              [
                ['wall', 'Draw Wall'],
                ['obstacle', 'Dynamic Obstacle'],
                ['walkable', 'Clear Cell'],
                ['exit', 'Add Exit'],
                ['stairs', 'Add Stairs'],
                ['elevator', 'Add Elevator'],
                ['place_person', 'Place Person'],
                ['place_sensor', 'Place Sensor'],
              ] as [BrushType, string][]
            ).map(([key, label]) => (
              <button
                key={key}
                onClick={() => setBrush(key)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                  brush === key
                    ? 'bg-blue-600 border-blue-400 text-white'
                    : 'bg-navy-950 border-navy-700 text-slate-300 hover:border-navy-500'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {brush === 'place_person' && (
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 p-3 rounded-xl bg-navy-950 border border-navy-800">
              <input
                value={pName}
                onChange={(e) => setPName(e.target.value)}
                placeholder="Occupant Name"
                className="px-3 py-1.5 rounded-lg bg-navy-900 border border-navy-700 text-xs text-white"
              />
              <select
                value={pCat}
                onChange={(e) => setPCat(e.target.value)}
                className="px-3 py-1.5 rounded-lg bg-navy-900 border border-navy-700 text-xs text-white"
              >
                <option value="disabled">Disabled (Tier 1)</option>
                <option value="wheelchair">Wheelchair (Tier 1)</option>
                <option value="injured">Injured (Tier 1)</option>
                <option value="elderly">Elderly (Tier 2)</option>
                <option value="child">Child (Tier 2)</option>
                <option value="women">Women (Tier 3)</option>
                <option value="standard">Standard (Tier 4)</option>
              </select>
              <label className="flex items-center gap-2 text-xs text-slate-300">
                <input type="checkbox" checked={pAssist} onChange={(e) => setPAssist(e.target.checked)} />
                Assistance Required
              </label>
            </div>
          )}

          {brush === 'place_sensor' && (
            <div className="grid grid-cols-2 gap-3 p-3 rounded-xl bg-navy-950 border border-navy-800">
              <select
                value={sType}
                onChange={(e) => setSType(e.target.value)}
                className="px-3 py-1.5 rounded-lg bg-navy-900 border border-navy-700 text-xs text-white"
              >
                <option value="smoke">Smoke Sensor</option>
                <option value="temperature">Temperature Sensor</option>
                <option value="gas">Gas Sensor</option>
                <option value="water_level">Water-Level Sensor</option>
                <option value="motion">Motion Sensor</option>
              </select>
              <input
                type="number"
                value={sThresh}
                onChange={(e) => setSThresh(Number(e.target.value))}
                placeholder="Alert Threshold"
                className="px-3 py-1.5 rounded-lg bg-navy-900 border border-navy-700 text-xs text-white"
              />
            </div>
          )}

          {activeFloor && (
            <GridMap
              building={buildingDetail}
              floor={activeFloor}
              onCellClick={handleCellClick}
              cellSize={25}
            />
          )}
        </div>

        {/* Right: Create Building & Manage Exits */}
        <div className="space-y-6">
          <form onSubmit={handleCreateBuilding} className="bg-navy-900 border border-navy-700 rounded-2xl p-5 space-y-3">
            <h2 className="text-base font-semibold text-white flex items-center gap-2">
              <Plus className="w-4 h-4 text-emerald-400" /> Create New Building
            </h2>
            <input
              required
              value={bName}
              onChange={(e) => setBName(e.target.value)}
              placeholder="e.g., City University Science Wing"
              className="w-full px-3 py-2 rounded-lg bg-navy-950 border border-navy-700 text-sm text-white"
            />
            <select
              value={bType}
              onChange={(e) => setBType(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-navy-950 border border-navy-700 text-sm text-white"
            >
              <option value="hospital">Hospital</option>
              <option value="office">Office Tower</option>
              <option value="university">University</option>
              <option value="mall">Shopping Mall</option>
              <option value="airport">Airport Terminal</option>
            </select>
            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="text-[11px] text-slate-400">Rows (5-100)</label>
                <input type="number" min={5} max={100} value={bRows} onChange={(e) => setBRows(Number(e.target.value))} className="w-full px-2 py-1.5 rounded bg-navy-950 border border-navy-700 text-xs text-white" />
              </div>
              <div>
                <label className="text-[11px] text-slate-400">Cols (5-100)</label>
                <input type="number" min={5} max={100} value={bCols} onChange={(e) => setBCols(Number(e.target.value))} className="w-full px-2 py-1.5 rounded bg-navy-950 border border-navy-700 text-xs text-white" />
              </div>
              <div>
                <label className="text-[11px] text-slate-400">Floors</label>
                <input type="number" min={1} max={10} value={bFloors} onChange={(e) => setBFloors(Number(e.target.value))} className="w-full px-2 py-1.5 rounded bg-navy-950 border border-navy-700 text-xs text-white" />
              </div>
            </div>
            <button type="submit" className="w-full py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold">
              Create Facility
            </button>
          </form>

          <div className="bg-navy-900 border border-navy-700 rounded-2xl p-5 space-y-3">
            <h2 className="text-base font-semibold text-white flex items-center gap-2">
              <DoorOpen className="w-4 h-4 text-emerald-400" /> Exits & Assembly Points
            </h2>
            <div className="space-y-2">
              {buildingDetail.exits.map((ex) => (
                <div key={ex.id} className="p-3 rounded-xl bg-navy-950 border border-navy-800 flex items-center justify-between text-xs">
                  <div>
                    <div className="font-semibold text-white">{ex.name}</div>
                    <div className="text-slate-400">
                      Load {ex.current_load}/{ex.capacity} · {ex.is_accessible ? 'Accessible' : 'Standard'}
                    </div>
                  </div>
                  <button
                    onClick={() => handleToggleExit(ex.id, ex.is_blocked)}
                    className={`px-2.5 py-1 rounded-lg font-semibold ${
                      ex.is_blocked ? 'bg-red-500/20 text-red-300 border border-red-500/40' : 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
                    }`}
                  >
                    {ex.is_blocked ? 'Blocked (Open)' : 'Open (Block)'}
                  </button>
                </div>
              ))}
            </div>
            {buildingDetail.assembly_points.map((ap) => (
              <div key={ap.id} className="p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-xs">
                <div className="font-semibold text-emerald-300">{ap.name}</div>
                <div className="text-emerald-200/80">Checked-in: {ap.current_count} / Capacity {ap.capacity}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
