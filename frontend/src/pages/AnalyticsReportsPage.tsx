import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { BarChart3, Cpu, Download, Printer } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';

const PIE_COLORS = ['#ec4899', '#f97316', '#eab308', '#38bdf8'];

export const AnalyticsReportsPage: React.FC = () => {
  const { selectedBuildingId, overview } = useApp();
  const [algoData, setAlgoData] = useState<any>(null);
  const [reports, setReports] = useState<any>(null);
  const [mlMetrics, setMlMetrics] = useState<any>(null);
  const [crowd, setCrowd] = useState<any>(null);
  const [timeline, setTimeline] = useState<any[]>([]);

  // Interactive ML risk prediction sandbox
  const [predType, setPredType] = useState('fire');
  const [predInt, setPredInt] = useState(0.8);
  const [predDist, setPredDist] = useState(3.5);
  const [predModel, setPredModel] = useState('best');
  const [predResult, setPredResult] = useState<any>(null);

  useEffect(() => {
    if (!selectedBuildingId) return;
    Promise.all([
      api.getAlgorithmComparison(selectedBuildingId),
      api.getReports(selectedBuildingId),
      api.getModelMetrics(),
      api.getCrowdDensity(selectedBuildingId),
      api.getReplay(selectedBuildingId),
    ]).then(([alg, rep, ml, cr, rpl]) => {
      setAlgoData(alg);
      setReports(rep);
      setMlMetrics(ml);
      setCrowd(cr);
      setTimeline(rpl.timeline || []);
    });
  }, [selectedBuildingId]);

  const runMlPredict = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await api.predictRisk({
      hazard_type: predType,
      intensity: predInt,
      distance_from_source: predDist,
      model_choice: predModel,
    });
    setPredResult(res);
  };

  const algoChartRows = algoData
    ? Object.values(algoData.algorithms).map((a: any) => ({
        name: a.algorithm === 'astar' ? 'A*' : a.algorithm.toUpperCase(),
        avgRisk: a.avg_risk_score,
        avgDist: a.avg_distance,
        avgTime: a.avg_estimated_time,
        nodesExplored: a.total_nodes_explored,
        execMs: a.total_execution_time_ms,
      }))
    : [];

  const priorityRows = overview
    ? Object.entries(overview.priority_breakdown).map(([name, value]) => ({ name, value }))
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 no-print">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <BarChart3 className="w-6 h-6 text-blue-400" /> Analytics, Algorithm Comparison & Reports
          </h1>
          <p className="text-sm text-slate-400">
            Live BFS vs. Dijkstra vs. A* benchmarking, ML risk model evaluation, crowd congestion & exportable reports.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <a
            href={api.downloadCsvUrl(selectedBuildingId)}
            className="px-3.5 py-2 rounded-lg bg-navy-800 hover:bg-navy-700 border border-navy-600 text-xs font-semibold text-white flex items-center gap-1.5"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </a>
          <a
            href={api.downloadPdfUrl(selectedBuildingId)}
            className="px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-xs font-semibold text-white flex items-center gap-1.5"
          >
            <Download className="w-3.5 h-3.5" /> Download PDF Report
          </a>
          <button
            onClick={() => window.print()}
            className="px-3.5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white flex items-center gap-1.5"
          >
            <Printer className="w-3.5 h-3.5" /> Print Report
          </button>
        </div>
      </div>

      {/* Algorithm Comparison Cards + Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-navy-900 border border-navy-700 rounded-2xl p-5">
          <h2 className="text-base font-semibold text-white mb-4">BFS vs. Dijkstra vs. A* — Risk & Distance</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={algoChartRows}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip contentStyle={{ backgroundColor: '#0a1024', borderColor: '#243568' }} />
                <Legend />
                <Bar dataKey="avgRisk" name="Avg Risk Score" fill="#ef4444" radius={[4, 4, 0, 0]} />
                <Bar dataKey="avgDist" name="Avg Distance" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                <Bar dataKey="avgTime" name="Est. Time (s)" fill="#22c55e" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-navy-900 border border-navy-700 rounded-2xl p-5">
          <h2 className="text-base font-semibold text-white mb-4">Algorithm Nodes Explored & Exit Utilization</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={algoChartRows}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip contentStyle={{ backgroundColor: '#0a1024', borderColor: '#243568' }} />
                <Legend />
                <Bar dataKey="nodesExplored" name="Nodes Explored" fill="#a855f7" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Exit Utilization + Priority Distribution + Crowd Bottlenecks */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-navy-900 border border-navy-700 rounded-2xl p-5">
          <h2 className="text-base font-semibold text-white mb-4">Priority Tier Distribution</h2>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={priorityRows} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={75} label>
                  {priorityRows.map((_, i) => (
                    <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ backgroundColor: '#0a1024', borderColor: '#243568' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-navy-900 border border-navy-700 rounded-2xl p-5">
          <h2 className="text-base font-semibold text-white mb-3">Exit Utilization & Wait Estimates</h2>
          <div className="space-y-2.5">
            {(crowd?.exit_congestion || []).map((ex: any) => (
              <div key={ex.exit_id} className="p-3 rounded-xl bg-navy-950 border border-navy-800 text-xs">
                <div className="flex justify-between font-semibold text-white">
                  <span>{ex.exit_name}</span>
                  <span>{ex.current_load}/{ex.capacity} ({ex.utilization_pct}%)</span>
                </div>
                <div className="w-full bg-navy-800 h-2 rounded-full mt-2 overflow-hidden">
                  <div
                    className={`h-full ${ex.is_overcrowded ? 'bg-red-500' : 'bg-emerald-500'}`}
                    style={{ width: `${Math.min(100, ex.utilization_pct)}%` }}
                  />
                </div>
                <div className="text-[11px] text-slate-400 mt-1">
                  Est. queue wait: {ex.expected_wait_sec}s · Status: {ex.status}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-navy-900 border border-navy-700 rounded-2xl p-5">
          <h2 className="text-base font-semibold text-white mb-3">Emergency Event Timeline</h2>
          <div className="space-y-2 max-h-60 overflow-y-auto text-xs">
            {timeline.map((ev) => (
              <div key={ev.id} className="p-2.5 rounded-lg bg-navy-950 border border-navy-800">
                <div className="font-semibold text-amber-300 uppercase">
                  Tick {ev.tick} · {ev.event_type}
                </div>
                <div className="text-slate-400">
                  Intensity: {ev.intensity} · Affected cells: {ev.affected_count}
                </div>
              </div>
            ))}
            {timeline.length === 0 && <div className="text-slate-500">No hazard propagation events recorded yet.</div>}
          </div>
        </div>
      </div>

      {/* ML Risk Model Evaluation & Interactive Predictor */}
      <div className="bg-navy-900 border border-navy-700 rounded-2xl p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              <Cpu className="w-5 h-5 text-purple-400" /> ML Hazard Risk Prediction (Random Forest vs. Gradient Boosting)
            </h2>
            <p className="text-xs text-amber-300/90 mt-1">
              {mlMetrics?.experimental_notice}
            </p>
          </div>
          {mlMetrics?.best_model && (
            <span className="px-3 py-1 rounded-full bg-purple-500/20 border border-purple-500/40 text-purple-300 text-xs font-semibold">
              Active Best Model: {mlMetrics.best_model.replace('_', ' ').toUpperCase()}
            </span>
          )}
        </div>

        {mlMetrics?.models && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {Object.entries(mlMetrics.models).map(([name, m]: [string, any]) => (
              <div key={name} className="p-4 rounded-xl bg-navy-950 border border-navy-800 text-xs space-y-3">
                <div className="font-bold text-sm text-white uppercase">{name.replace('_', ' ')}</div>
                <div className="grid grid-cols-4 gap-2">
                  <div><div className="text-slate-400">Accuracy</div><div className="font-bold text-emerald-400">{(m.accuracy * 100).toFixed(1)}%</div></div>
                  <div><div className="text-slate-400">Precision</div><div className="font-bold text-blue-400">{(m.precision * 100).toFixed(1)}%</div></div>
                  <div><div className="text-slate-400">Recall</div><div className="font-bold text-cyan-400">{(m.recall * 100).toFixed(1)}%</div></div>
                  <div><div className="text-slate-400">F1-Score</div><div className="font-bold text-purple-400">{(m.f1_score * 100).toFixed(1)}%</div></div>
                </div>
                <div>
                  <div className="text-[11px] text-slate-400 mb-1">Confusion Matrix (Low / Med / High / Crit):</div>
                  <div className="grid grid-cols-4 gap-1 font-mono text-[10px]">
                    {m.confusion_matrix.flat().map((v: number, idx: number) => (
                      <div key={idx} className="bg-navy-900 border border-navy-700 rounded py-1 text-center text-slate-200">{v}</div>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Live ML Risk Inference Form */}
        <form onSubmit={runMlPredict} className="grid grid-cols-1 md:grid-cols-5 gap-3 items-end pt-2 border-t border-navy-800">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Hazard Type</label>
            <select value={predType} onChange={(e) => setPredType(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white">
              <option value="fire">Fire</option>
              <option value="gas_leakage">Gas Leakage</option>
              <option value="chemical_spill">Chemical Spill</option>
              <option value="flood">Flood</option>
              <option value="earthquake">Earthquake</option>
              <option value="blackout">Blackout</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Intensity (0.1-1.0)</label>
            <input type="number" step="0.05" min={0.1} max={1} value={predInt} onChange={(e) => setPredInt(Number(e.target.value))} className="w-full px-3 py-2 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white" />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Distance (cells)</label>
            <input type="number" step="0.5" min={0} max={30} value={predDist} onChange={(e) => setPredDist(Number(e.target.value))} className="w-full px-3 py-2 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white" />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Classifier</label>
            <select value={predModel} onChange={(e) => setPredModel(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-navy-950 border border-navy-700 text-xs text-white">
              <option value="best">Best Model</option>
              <option value="random_forest">Random Forest</option>
              <option value="gradient_boosting">Gradient Boosting</option>
            </select>
          </div>
          <button type="submit" className="py-2 px-4 rounded-lg bg-purple-600 hover:bg-purple-500 text-white text-xs font-semibold">
            Predict Experimental Risk
          </button>
        </form>

        {predResult && (
          <div className="p-4 rounded-xl bg-purple-500/10 border border-purple-500/30 text-xs flex flex-wrap items-center justify-between gap-4">
            <div>
              <span className="text-slate-300">Predicted Risk Level: </span>
              <span className="font-bold uppercase text-white">{predResult.predicted_level}</span>
              <span className="ml-3 text-slate-400">(Estimated Score: {predResult.estimated_risk_score}/100 via {predResult.model_used})</span>
            </div>
            <div className="text-[11px] text-amber-300">{predResult.disclaimer}</div>
          </div>
        )}
      </div>
    </div>
  );
};
