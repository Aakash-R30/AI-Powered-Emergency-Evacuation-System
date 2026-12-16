import React, { useState } from 'react';
import { QRCodeSVG } from 'qrcode.react';
import { CheckCircle2, QrCode, X } from 'lucide-react';
import { PersonInfo } from '../types';
import { api } from '../services/api';

interface QRModalProps {
  person: PersonInfo;
  onClose: () => void;
  onCheckedIn: () => void;
}

export const QRCheckInModal: React.FC<QRModalProps> = ({ person, onClose, onCheckedIn }) => {
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(person.evacuation_status === 'evacuated');
  const [error, setError] = useState('');

  const handleCheckIn = async () => {
    setLoading(true);
    setError('');
    try {
      await api.qrCheckin(person.qr_token);
      setDone(true);
      onCheckedIn();
    } catch (e: any) {
      setError(e.message || 'Check-in failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-navy-900 border border-navy-700 rounded-2xl max-w-sm w-full p-6 shadow-2xl">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2 text-white font-semibold">
            <QrCode className="w-5 h-5 text-blue-400" />
            <span>Evacuation QR Check-In Pass</span>
          </div>
          <button onClick={onClose} className="text-slate-400 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="bg-white rounded-xl p-4 flex flex-col items-center justify-center mb-4">
          <QRCodeSVG value={person.qr_token} size={170} />
          <div className="mt-2 font-mono text-xs text-slate-700 font-semibold">{person.qr_token}</div>
        </div>

        <div className="space-y-1 text-sm mb-5">
          <div className="text-white font-semibold">{person.name}</div>
          <div className="text-slate-400 text-xs">
            Code: {person.person_code} · Category: {person.mobility_category} · Priority Tier {person.priority_tier}
          </div>
        </div>

        {error && <div className="text-xs text-red-400 mb-3">{error}</div>}

        {done ? (
          <div className="w-full py-2.5 px-4 rounded-xl bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-sm font-semibold flex items-center justify-center gap-2">
            <CheckCircle2 className="w-4 h-4" /> Checked In at Assembly Point
          </div>
        ) : (
          <button
            onClick={handleCheckIn}
            disabled={loading}
            className="w-full py-2.5 px-4 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-sm font-semibold transition"
          >
            {loading ? 'Processing Check-In...' : 'Confirm QR Check-In (Mark Evacuated)'}
          </button>
        )}
      </div>
    </div>
  );
};
