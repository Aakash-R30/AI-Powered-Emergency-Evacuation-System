import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { KeyRound, ShieldAlert, UserPlus } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export const AuthPage: React.FC = () => {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('coordinator@evacuation.ai');
  const [password, setPassword] = useState('Coord@123');
  const [fullName, setFullName] = useState('');
  const [role, setRole] = useState('coordinator');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const { login, register } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      if (mode === 'login') {
        await login(email, password);
      } else {
        await register(email, fullName, password, role);
      }
      navigate('/dashboard');
    } catch (err: any) {
      setError(err.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-navy-950 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-navy-900 border border-navy-700 rounded-2xl p-8 shadow-2xl">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-10 h-10 rounded-xl bg-red-500/20 border border-red-500/40 flex items-center justify-center">
            <ShieldAlert className="w-5 h-5 text-red-400" />
          </div>
          <div>
            <h1 className="text-base font-bold text-white leading-tight">AI-Powered Emergency Evacuation System</h1>
            <p className="text-xs text-slate-400">Role-based Command Authentication</p>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2 bg-navy-950 p-1 rounded-xl mb-6 border border-navy-800">
          <button
            type="button"
            onClick={() => setMode('login')}
            className={`py-2 text-sm font-semibold rounded-lg flex items-center justify-center gap-1.5 transition ${
              mode === 'login' ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-white'
            }`}
          >
            <KeyRound className="w-4 h-4" /> Sign In
          </button>
          <button
            type="button"
            onClick={() => setMode('register')}
            className={`py-2 text-sm font-semibold rounded-lg flex items-center justify-center gap-1.5 transition ${
              mode === 'register' ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-white'
            }`}
          >
            <UserPlus className="w-4 h-4" /> Register
          </button>
        </div>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-red-500/15 border border-red-500/40 text-xs text-red-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === 'register' && (
            <>
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Dr. Sarah Chen"
                  className="w-full px-3 py-2.5 rounded-lg bg-navy-950 border border-navy-700 text-sm text-white focus:outline-none focus:border-blue-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Operational Role</label>
                <select
                  value={role}
                  onChange={(e) => setRole(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-lg bg-navy-950 border border-navy-700 text-sm text-white focus:outline-none focus:border-blue-500"
                >
                  <option value="coordinator">Emergency Coordinator</option>
                  <option value="responder">First Responder</option>
                  <option value="viewer">Viewer</option>
                </select>
              </div>
            </>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Email Address</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-3 py-2.5 rounded-lg bg-navy-950 border border-navy-700 text-sm text-white focus:outline-none focus:border-blue-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Password</label>
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-3 py-2.5 rounded-lg bg-navy-950 border border-navy-700 text-sm text-white focus:outline-none focus:border-blue-500"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-semibold text-sm transition"
          >
            {loading ? 'Authenticating...' : mode === 'login' ? 'Sign In to Command Center' : 'Create Account'}
          </button>
        </form>

        <div className="mt-6 pt-5 border-t border-navy-800">
          <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2.5">
            Seeded Demo Accounts
          </div>
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={() => {
                setMode('login');
                setEmail('admin@evacuation.ai');
                setPassword('Admin@123');
              }}
              className="p-2.5 rounded-lg bg-navy-950 hover:bg-navy-800 border border-navy-700 text-left transition"
            >
              <div className="text-xs font-semibold text-blue-300">Admin Account</div>
              <div className="text-[11px] text-slate-400 truncate">admin@evacuation.ai</div>
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('login');
                setEmail('coordinator@evacuation.ai');
                setPassword('Coord@123');
              }}
              className="p-2.5 rounded-lg bg-navy-950 hover:bg-navy-800 border border-navy-700 text-left transition"
            >
              <div className="text-xs font-semibold text-emerald-300">Coordinator</div>
              <div className="text-[11px] text-slate-400 truncate">coordinator@evacuation.ai</div>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
