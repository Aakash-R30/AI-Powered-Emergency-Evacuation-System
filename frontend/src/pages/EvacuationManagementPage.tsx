import React, { useState } from 'react';
import { CheckCircle2, QrCode, ShieldCheck, Users } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';
import { PersonInfo } from '../types';
import { QRCheckInModal } from '../components/QRCheckInModal';

export const EvacuationManagementPage: React.FC = () => {
  const { buildingDetail, selectedBuildingId, refreshAll } = useApp();
  const [filterCat, setFilterCat] = useState('all');
  const [filterStatus, setFilterStatus] = useState('all');
  const [qrPerson, setQrPerson] = useState<PersonInfo | null>(null);

  if (!buildingDetail) return <div className="p-6 text-slate-400">Loading evacuation queue...</div>;

  const floorsMap = new Map(buildingDetail.floors.map((f) => [f.id, f.name]));
  const exitsMap = new Map(buildingDetail.exits.map((e) => [e.id, e.name]));

  const filtered = buildingDetail.people.filter((p) => {
    if (filterCat !== 'all' && p.mobility_category !== filterCat) return false;
    if (filterStatus !== 'all' && p.evacuation_status !== filterStatus) return false;
    return true;
  });

  const handleOverride = async (personId: number, tier: number | null) => {
    await api.updatePerson(personId, { priority_override: tier });
    await refreshAll();
  };

  const handleMarkAssisted = async (person: PersonInfo) => {
    await api.updatePerson(person.id, {
      assistance_required: !person.assistance_required,
      evacuation_status: !person.assistance_required ? 'assisted' : 'evacuating',
    });
    await refreshAll();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Users className="w-6 h-6 text-emerald-400" /> Priority-Based Evacuation Management
          </h1>
          <p className="text-sm text-slate-400">
            Transparent, configurable priority queue (Disabled → Elderly → Women → Standard) with coordinator override & QR check-in.
          </p>
        </div>

        <button
          onClick={async () => {
            await api.completeEvacuation(selectedBuildingId);
            await refreshAll();
          }}
          className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center gap-1.5"
        >
          <CheckCircle2 className="w-4 h-4" /> Complete All Check-Ins
        </button>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-3 bg-navy-900 border border-navy-700 rounded-xl p-4">
        <select
          value={filterCat}
          onChange={(e) => setFilterCat(e.target.value)}
          className="px-3 py-1.5 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white"
        >
          <option value="all">All Mobility Categories</option>
          <option value="disabled">Disabled</option>
          <option value="wheelchair">Wheelchair</option>
          <option value="injured">Injured</option>
          <option value="elderly">Elderly</option>
          <option value="child">Child</option>
          <option value="women">Women</option>
          <option value="standard">Standard</option>
        </select>

        <select
          value={filterStatus}
          onChange={(e) => setFilterStatus(e.target.value)}
          className="px-3 py-1.5 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white"
        >
          <option value="all">All Statuses</option>
          <option value="waiting">Waiting</option>
          <option value="evacuating">Evacuating</option>
          <option value="assisted">Assisted</option>
          <option value="evacuated">Evacuated</option>
          <option value="trapped">Trapped</option>
        </select>
      </div>

      {/* Priority Queue Table */}
      <div className="bg-navy-900 border border-navy-700 rounded-2xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-navy-950 text-slate-400 uppercase tracking-wider border-b border-navy-800">
              <tr>
                <th className="py-3 px-4">Priority</th>
                <th className="py-3 px-4">Occupant</th>
                <th className="py-3 px-4">Category</th>
                <th className="py-3 px-4">Location</th>
                <th className="py-3 px-4">Assigned Exit</th>
                <th className="py-3 px-4">Est. Time</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4">Override</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-navy-800">
              {filtered.map((p) => (
                <tr key={p.id} className="hover:bg-navy-800/40 transition">
                  <td className="py-3 px-4">
                    <span
                      className={`px-2 py-0.5 rounded font-bold ${
                        p.priority_tier === 1
                          ? 'bg-pink-500/20 text-pink-300 border border-pink-500/40'
                          : p.priority_tier === 2
                          ? 'bg-orange-500/20 text-orange-300 border border-orange-500/40'
                          : p.priority_tier === 3
                          ? 'bg-yellow-500/20 text-yellow-300 border border-yellow-500/40'
                          : 'bg-blue-500/20 text-blue-300 border border-blue-500/40'
                      }`}
                    >
                      T{p.priority_tier} ({p.priority_score})
                    </span>
                  </td>
                  <td className="py-3 px-4">
                    <div className="font-semibold text-white">{p.name}</div>
                    <div className="text-[11px] text-slate-400">{p.person_code} · {p.medical_notes}</div>
                  </td>
                  <td className="py-3 px-4 capitalize text-slate-200">{p.mobility_category}</td>
                  <td className="py-3 px-4 text-slate-300">
                    {floorsMap.get(p.floor_id) || `F${p.floor_id}`} ({p.row},{p.col})
                  </td>
                  <td className="py-3 px-4 text-emerald-300">
                    {p.assigned_exit_id ? exitsMap.get(p.assigned_exit_id) || 'Exit' : 'Unassigned'}
                  </td>
                  <td className="py-3 px-4 font-mono text-slate-200">{p.estimated_evac_time}s</td>
                  <td className="py-3 px-4">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[11px] font-semibold uppercase ${
                        p.evacuation_status === 'evacuated'
                          ? 'bg-emerald-500/20 text-emerald-300'
                          : p.evacuation_status === 'trapped'
                          ? 'bg-red-500/20 text-red-300'
                          : p.evacuation_status === 'assisted'
                          ? 'bg-purple-500/20 text-purple-300'
                          : 'bg-blue-500/20 text-blue-300'
                      }`}
                    >
                      {p.evacuation_status}
                    </span>
                  </td>
                  <td className="py-3 px-4">
                    <select
                      value={p.priority_override ?? ''}
                      onChange={(e) => handleOverride(p.id, e.target.value ? Number(e.target.value) : null)}
                      className="bg-navy-950 border border-navy-700 rounded px-2 py-1 text-[11px] text-white"
                    >
                      <option value="">Auto</option>
                      <option value="1">Tier 1</option>
                      <option value="2">Tier 2</option>
                      <option value="3">Tier 3</option>
                      <option value="4">Tier 4</option>
                    </select>
                  </td>
                  <td className="py-3 px-4 text-right space-x-2 whitespace-nowrap">
                    <button
                      onClick={() => handleMarkAssisted(p)}
                      className="px-2 py-1 rounded bg-navy-800 hover:bg-navy-700 border border-navy-600 text-slate-200"
                      title="Toggle Assisted Evacuation"
                    >
                      <ShieldCheck className="w-3.5 h-3.5 inline" /> Assist
                    </button>
                    <button
                      onClick={() => setQrPerson(p)}
                      className="px-2 py-1 rounded bg-blue-600/20 hover:bg-blue-600/40 border border-blue-500/40 text-blue-300"
                      title="QR Pass & Check-in"
                    >
                      <QrCode className="w-3.5 h-3.5 inline" /> QR Pass
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {qrPerson && (
        <QRCheckInModal
          person={qrPerson}
          onClose={() => setQrPerson(null)}
          onCheckedIn={refreshAll}
        />
      )}
    </div>
  );
};
