import React, { useState } from 'react';
import { Bot, Send, Sparkles } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';

interface ChatMsg {
  role: 'user' | 'assistant';
  text: string;
  actions?: string[];
  mode?: string;
}

const QUICK_PROMPTS = [
  'Which exit is safest?',
  'Which floor is most dangerous?',
  'How many people have evacuated?',
  'Which people need assistance?',
  'Which routes are blocked?',
  'What is the current emergency situation?',
];

export const AIAssistantPage: React.FC = () => {
  const { selectedBuildingId, buildingDetail } = useApp();
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<ChatMsg[]>([
    {
      role: 'assistant',
      text: 'Hello! I am the AI-Powered Emergency Evacuation System Assistant. Every answer I provide is grounded strictly in verified live backend telemetry for your active building.',
      mode: 'verified_backend_engine',
    },
  ]);

  const sendQuery = async (q: string) => {
    if (!q.trim()) return;
    const question = q.trim();
    setMessages((prev) => [...prev, { role: 'user', text: question }]);
    setInput('');
    setLoading(true);
    try {
      const res = await api.askAssistant(selectedBuildingId, question);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.answer,
          actions: res.suggested_actions,
          mode: res.mode,
        },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: `Error querying live context: ${err.message}` },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <Bot className="w-6 h-6 text-purple-400" /> AI Emergency Assistant
        </h1>
        <p className="text-sm text-slate-400">
          Context-aware operational advisor for <span className="text-white font-semibold">{buildingDetail?.name}</span>. Never fabricates routes or unverified instructions.
        </p>
      </div>

      {/* Quick Prompt Chips */}
      <div className="flex flex-wrap gap-2">
        {QUICK_PROMPTS.map((q) => (
          <button
            key={q}
            onClick={() => sendQuery(q)}
            className="px-3 py-1.5 rounded-full bg-navy-900 hover:bg-navy-800 border border-navy-700 text-xs text-slate-200 flex items-center gap-1.5 transition"
          >
            <Sparkles className="w-3 h-3 text-purple-400" /> {q}
          </button>
        ))}
      </div>

      {/* Chat Transcript */}
      <div className="bg-navy-900 border border-navy-700 rounded-2xl p-5 h-[440px] flex flex-col">
        <div className="flex-1 overflow-y-auto space-y-4 pr-2">
          {messages.map((m, idx) => (
            <div key={idx} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div
                className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm whitespace-pre-line ${
                  m.role === 'user'
                    ? 'bg-blue-600 text-white'
                    : 'bg-navy-950 border border-navy-800 text-slate-200'
                }`}
              >
                <div>
                  {m.text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, i) => {
                    if (part.startsWith('**') && part.endsWith('**')) {
                      return <strong key={i} className="font-semibold text-white">{part.slice(2, -2)}</strong>;
                    }
                    if (part.startsWith('`') && part.endsWith('`')) {
                      return <code key={i} className="px-1 py-0.5 rounded bg-navy-800 text-cyan-300 text-xs font-mono">{part.slice(1, -1)}</code>;
                    }
                    return <React.Fragment key={i}>{part}</React.Fragment>;
                  })}
                </div>
                {m.actions && m.actions.length > 0 && (
                  <div className="mt-2.5 pt-2 border-t border-navy-800 flex flex-wrap gap-1.5">
                    {m.actions.map((a) => (
                      <span key={a} className="px-2 py-0.5 rounded bg-purple-500/15 border border-purple-500/30 text-[11px] text-purple-300">
                        {a}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}
          {loading && <div className="text-xs text-slate-400">Analyzing live building state...</div>}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuery(input);
          }}
          className="mt-4 pt-3 border-t border-navy-800 flex gap-2"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about safest exits, hazardous floors, assisted occupants..."
            className="flex-1 px-4 py-2.5 rounded-xl bg-navy-950 border border-navy-700 text-sm text-white focus:outline-none focus:border-blue-500"
          />
          <button
            type="submit"
            disabled={loading}
            className="px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold flex items-center gap-1.5"
          >
            <Send className="w-4 h-4" /> Ask
          </button>
        </form>
      </div>
    </div>
  );
};
