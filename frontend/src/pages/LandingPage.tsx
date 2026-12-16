import React from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Activity,
  ArrowRight,
  Bot,
  Cpu,
  Flame,
  Layers,
  Navigation,
  ShieldAlert,
  ShieldCheck,
  Users,
} from 'lucide-react';

export const LandingPage: React.FC = () => {
  const navigate = useNavigate();

  const features = [
    {
      icon: Navigation,
      title: 'Safety-First Pathfinding',
      desc: 'Compares BFS, Dijkstra, and A* over multi-floor 2D grids with dynamic hazard weights, exit capacities, and accessible elevator/stair routing.',
      color: 'text-emerald-400 bg-emerald-500/15 border-emerald-500/30',
    },
    {
      icon: Flame,
      title: 'Dynamic Disaster Engine',
      desc: 'Simulates fire, flood, earthquake, gas leakage, blackout, and chemical spills—including multi-hazard simultaneous propagation and real-time rerouting.',
      color: 'text-red-400 bg-red-500/15 border-red-500/30',
    },
    {
      icon: Users,
      title: 'Priority-Based Scheduling',
      desc: 'Prioritizes disabled, wheelchair, injured, elderly, children, and vulnerable occupants with transparent, coordinator-overrideable rules.',
      color: 'text-orange-400 bg-orange-500/15 border-orange-500/30',
    },
    {
      icon: Cpu,
      title: 'ML Risk & Crowd Analytics',
      desc: 'Evaluates Random Forest vs. Gradient Boosting risk classifiers alongside live crowd density bottleneck detection and exit utilization telemetry.',
      color: 'text-blue-400 bg-blue-500/15 border-blue-500/30',
    },
    {
      icon: Activity,
      title: 'Live WebSockets & IoT Sensors',
      desc: 'Streams smoke, temperature, gas, water-level, and motion sensor readings with instant critical alert banners and voice alerts.',
      color: 'text-cyan-400 bg-cyan-500/15 border-cyan-500/30',
    },
    {
      icon: Bot,
      title: 'Grounded AI Emergency Assistant',
      desc: 'Answers operational queries about safest exits, hazardous floors, and assisted evacuees directly from live backend database state.',
      color: 'text-purple-400 bg-purple-500/15 border-purple-500/30',
    },
  ];

  return (
    <div className="min-h-screen bg-navy-950 text-slate-100">
      <header className="border-b border-navy-800 bg-navy-900/70 backdrop-blur sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-red-500/20 border border-red-500/40 flex items-center justify-center">
              <ShieldAlert className="w-5 h-5 text-red-400" />
            </div>
            <span className="font-bold text-base sm:text-lg tracking-tight">AI-Powered Emergency Evacuation System</span>
          </div>
          <div className="flex items-center gap-3">
            <button
              onClick={() => navigate('/auth')}
              className="px-4 py-2 text-sm font-medium text-slate-300 hover:text-white transition"
            >
              Sign In
            </button>
            <button
              onClick={() => navigate('/dashboard')}
              className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-sm font-semibold text-white flex items-center gap-2 transition"
            >
              Launch Command Center <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </header>

      <section className="max-w-7xl mx-auto px-6 pt-16 pb-12">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          className="max-w-3xl"
        >
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-red-500/15 border border-red-500/30 text-red-300 text-xs font-semibold mb-6">
            <ShieldCheck className="w-4 h-4" />
            Smart Emergency Evacuation & Disaster Response Platform
          </div>
          <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-white leading-tight">
            Find the <span className="text-emerald-400">Safest Evacuation Route</span>, Not Just the Shortest.
          </h1>
          <p className="mt-5 text-lg text-slate-300 leading-relaxed">
            Built for hospitals, universities, airports, and corporate campuses. The AI-Powered Emergency Evacuation System combines multi-floor graph pathfinding (BFS, Dijkstra, A*), dynamic hazard propagation, priority-aware scheduling, ML risk modeling, and real-time WebSocket command telemetry.
          </p>

          <div className="mt-8 flex flex-wrap gap-4">
            <button
              onClick={() => navigate('/simulation')}
              className="px-6 py-3 rounded-xl bg-red-600 hover:bg-red-500 text-white font-semibold flex items-center gap-2 shadow-lg shadow-red-600/25 transition"
            >
              Start Disaster Simulation <Flame className="w-4 h-4" />
            </button>
            <button
              onClick={() => navigate('/map')}
              className="px-6 py-3 rounded-xl bg-navy-800 hover:bg-navy-700 border border-navy-600 text-white font-semibold flex items-center gap-2 transition"
            >
              Open Live Evacuation Map <Layers className="w-4 h-4" />
            </button>
          </div>
        </motion.div>

        <div className="mt-16 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {features.map((f) => {
            const Icon = f.icon;
            return (
              <div
                key={f.title}
                className="bg-navy-900 border border-navy-700/70 rounded-2xl p-6 hover:border-navy-500 transition"
              >
                <div className={`w-11 h-11 rounded-xl border flex items-center justify-center mb-4 ${f.color}`}>
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="text-lg font-semibold text-white mb-2">{f.title}</h3>
                <p className="text-sm text-slate-400 leading-relaxed">{f.desc}</p>
              </div>
            );
          })}
        </div>

        <div className="mt-14 bg-navy-900/90 border border-navy-700/70 rounded-2xl p-6 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
          <div>
            <h2 className="text-lg font-bold text-white">Production Full-Stack Architecture</h2>
            <p className="text-sm text-slate-400 mt-1">
              React + TypeScript + Tailwind + Recharts · FastAPI + WebSockets + SQLAlchemy + JWT RBAC · Scikit-Learn + NetworkX + ReportLab PDF/CSV
            </p>
          </div>
          <button
            onClick={() => navigate('/auth')}
            className="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold shrink-0 transition"
          >
            Sign In / Demo Mode
          </button>
        </div>
      </section>
    </div>
  );
};
