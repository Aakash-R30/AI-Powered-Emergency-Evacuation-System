import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { api } from '../services/api';
import { AnalyticsOverview, BuildingDetail, BuildingSummary, NotificationItem } from '../types';

interface AppContextType {
  buildings: BuildingSummary[];
  selectedBuildingId: number;
  setSelectedBuildingId: (id: number) => void;
  buildingDetail: BuildingDetail | null;
  overview: AnalyticsOverview | null;
  notifications: NotificationItem[];
  wsConnected: boolean;
  voiceEnabled: boolean;
  setVoiceEnabled: (v: boolean) => void;
  speakAlert: (text: string) => void;
  refreshAll: () => Promise<void>;
  algorithm: 'bfs' | 'dijkstra' | 'astar';
  setAlgorithm: (a: 'bfs' | 'dijkstra' | 'astar') => void;
  offlineMode: boolean;
}

const AppContext = createContext<AppContextType>({} as AppContextType);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [buildings, setBuildings] = useState<BuildingSummary[]>([]);
  const [selectedBuildingId, setSelectedBuildingId] = useState<number>(1);
  const [buildingDetail, setBuildingDetail] = useState<BuildingDetail | null>(null);
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [wsConnected, setWsConnected] = useState(false);
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const [algorithm, setAlgorithm] = useState<'bfs' | 'dijkstra' | 'astar'>('astar');
  const [offlineMode, setOfflineMode] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);

  const speakAlert = useCallback(
    (text: string) => {
      if (!voiceEnabled || typeof window === 'undefined' || !('speechSynthesis' in window)) return;
      try {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(text);
        utter.rate = 1.05;
        utter.pitch = 1.0;
        window.speechSynthesis.speak(utter);
      } catch {
        // ignore speech synthesis failures
      }
    },
    [voiceEnabled]
  );

  const refreshAll = useCallback(async () => {
    try {
      const list = await api.listBuildings();
      setBuildings(list);
      const targetId = list.some((b) => b.id === selectedBuildingId)
        ? selectedBuildingId
        : list[0]?.id ?? 1;
      if (targetId !== selectedBuildingId && list.length > 0) {
        setSelectedBuildingId(targetId);
      }
      if (targetId) {
        const [detail, ov, notifs] = await Promise.all([
          api.getBuilding(targetId),
          api.getOverview(targetId),
          api.getNotifications(targetId),
        ]);
        setBuildingDetail(detail);
        setOverview(ov);
        setNotifications(notifs);
        setOfflineMode(false);
      }
    } catch {
      // Fallback to cached map if backend temporarily unreachable
      const cached = localStorage.getItem(`evac_sys_offline_map_${selectedBuildingId}`);
      if (cached) {
        setBuildingDetail(JSON.parse(cached).data);
        setOfflineMode(true);
      }
    }
  }, [selectedBuildingId]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    if (!selectedBuildingId) return;
    const apiUrl = import.meta.env.VITE_API_URL as string | undefined;
    let wsUrl: string;
    if (apiUrl) {
      const parsed = new URL(apiUrl);
      const wsProto = parsed.protocol === 'https:' ? 'wss:' : 'ws:';
      wsUrl = `${wsProto}//${parsed.host}/ws/${selectedBuildingId}`;
    } else {
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      wsUrl = `${proto}//${window.location.host}/ws/${selectedBuildingId}`;
    }
    let closed = false;
    try {
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;
      ws.onopen = () => {
        if (!closed) setWsConnected(true);
      };
      ws.onclose = () => {
        if (!closed) setWsConnected(false);
      };
      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (msg.event && msg.event !== 'connected' && msg.event !== 'pong') {
            refreshAll();
            if (msg.event === 'hazard_detected') {
              speakAlert(`Alert. New ${msg.data?.hazard_type || 'hazard'} detected. Evacuation routes recalculated.`);
            } else if (msg.event === 'evacuation_completed') {
              speakAlert('All building occupants have evacuated safely.');
            }
          }
        } catch {
          // ignore malformed ws message
        }
      };
    } catch {
      setWsConnected(false);
    }
    return () => {
      closed = true;
      wsRef.current?.close();
    };
  }, [selectedBuildingId, refreshAll, speakAlert]);

  return (
    <AppContext.Provider
      value={{
        buildings,
        selectedBuildingId,
        setSelectedBuildingId,
        buildingDetail,
        overview,
        notifications,
        wsConnected,
        voiceEnabled,
        setVoiceEnabled,
        speakAlert,
        refreshAll,
        algorithm,
        setAlgorithm,
        offlineMode,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export const useApp = () => useContext(AppContext);
