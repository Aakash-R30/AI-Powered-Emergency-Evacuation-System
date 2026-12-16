const API_BASE = import.meta.env.VITE_API_URL || '';

export function getStoredToken(): string | null {
  return localStorage.getItem('evac_sys_token');
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem('evac_sys_token', token);
  } else {
    localStorage.removeItem('evac_sys_token');
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err.detail) {
        message = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail);
      }
    } catch {
      // ignore parse failure
    }
    throw new Error(message);
  }

  return res.json() as Promise<T>;
}

export const api = {
  // Auth
  login: (email: string, password: string) =>
    request<{ access_token: string; user: any }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  register: (email: string, full_name: string, password: string, role: string) =>
    request<{ access_token: string; user: any }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, full_name, password, role }),
    }),
  getMe: () => request<any>('/api/auth/me'),
  listUsers: () => request<any[]>('/api/auth/users'),
  updateUserRole: (userId: number, roleName: string) =>
    request<any>(`/api/auth/users/${userId}/role?role_name=${encodeURIComponent(roleName)}`, {
      method: 'PATCH',
    }),

  // Buildings
  listBuildings: () => request<any[]>('/api/buildings'),
  getBuilding: async (id: number) => {
    try {
      const data = await request<any>(`/api/buildings/${id}`);
      localStorage.setItem(`evac_sys_offline_map_${id}`, JSON.stringify({ cachedAt: new Date().toISOString(), data }));
      return data;
    } catch (err) {
      const cached = localStorage.getItem(`evac_sys_offline_map_${id}`);
      if (cached) {
        return JSON.parse(cached).data;
      }
      throw err;
    }
  },
  createBuilding: (payload: any) =>
    request<any>('/api/buildings', { method: 'POST', body: JSON.stringify(payload) }),
  addFloor: (buildingId: number, payload: any) =>
    request<any>(`/api/buildings/${buildingId}/floors`, { method: 'POST', body: JSON.stringify(payload) }),
  updateFloorGrid: (floorId: number, edits: any[]) =>
    request<any>(`/api/buildings/floors/${floorId}/grid`, {
      method: 'PUT',
      body: JSON.stringify({ edits }),
    }),
  updateExit: (exitId: number, payload: any) =>
    request<any>(`/api/buildings/exits/${exitId}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  createAssemblyPoint: (payload: any) =>
    request<any>('/api/buildings/assembly-points', { method: 'POST', body: JSON.stringify(payload) }),

  // People
  listPeople: (buildingId: number) => request<any[]>(`/api/people?building_id=${buildingId}`),
  createPerson: (payload: any) =>
    request<any>('/api/people', { method: 'POST', body: JSON.stringify(payload) }),
  updatePerson: (personId: number, payload: any) =>
    request<any>(`/api/people/${personId}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deletePerson: (personId: number) =>
    request<any>(`/api/people/${personId}`, { method: 'DELETE' }),
  qrCheckin: (qrToken: string) =>
    request<any>(`/api/people/checkin/${encodeURIComponent(qrToken)}`, { method: 'POST' }),

  // Hazards
  listHazards: (buildingId: number) => request<any[]>(`/api/hazards?building_id=${buildingId}`),
  createHazard: (payload: any) =>
    request<any>('/api/hazards', { method: 'POST', body: JSON.stringify(payload) }),
  updateHazard: (hazardId: number, payload: any) =>
    request<any>(`/api/hazards/${hazardId}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deleteHazard: (hazardId: number) =>
    request<any>(`/api/hazards/${hazardId}`, { method: 'DELETE' }),
  simulateHazards: (buildingId: number, steps = 1, speed_multiplier = 1.0) =>
    request<any>('/api/hazards/simulate', {
      method: 'POST',
      body: JSON.stringify({ building_id: buildingId, steps, speed_multiplier }),
    }),

  // Evacuation
  startEvacuation: (buildingId: number, algorithm = 'astar') =>
    request<any>('/api/evacuation/start', {
      method: 'POST',
      body: JSON.stringify({ building_id: buildingId, algorithm }),
    }),
  calculateRoutes: (buildingId: number, algorithm = 'astar') =>
    request<any>('/api/evacuation/calculate-routes', {
      method: 'POST',
      body: JSON.stringify({ building_id: buildingId, algorithm }),
    }),
  reroute: (buildingId: number, algorithm = 'astar') =>
    request<any>('/api/evacuation/reroute', {
      method: 'POST',
      body: JSON.stringify({ building_id: buildingId, algorithm }),
    }),
  stepEvacuation: (buildingId: number, steps = 1, speed_multiplier = 1.0, advance_hazards = true) =>
    request<any>('/api/evacuation/step', {
      method: 'POST',
      body: JSON.stringify({ building_id: buildingId, steps, speed_multiplier, advance_hazards }),
    }),
  pauseEvacuation: (buildingId: number) =>
    request<any>(`/api/evacuation/pause?building_id=${buildingId}`, { method: 'POST' }),
  resetEvacuation: (buildingId: number) =>
    request<any>(`/api/evacuation/reset?building_id=${buildingId}`, { method: 'POST' }),
  completeEvacuation: (buildingId: number) =>
    request<any>('/api/evacuation/complete', {
      method: 'POST',
      body: JSON.stringify({ building_id: buildingId }),
    }),
  getEvacuationStatus: (buildingId: number) =>
    request<any>(`/api/evacuation/status?building_id=${buildingId}`),
  getReplay: (buildingId: number) => request<any>(`/api/evacuation/replay/${buildingId}`),

  // Sensors
  listSensors: (buildingId: number) => request<any[]>(`/api/sensors?building_id=${buildingId}`),
  createSensor: (payload: any) =>
    request<any>('/api/sensors', { method: 'POST', body: JSON.stringify(payload) }),
  sendSensorReading: (sensor_id: number, value: number, is_simulated = false) =>
    request<any>('/api/sensors/readings', {
      method: 'POST',
      body: JSON.stringify({ sensor_id, value, is_simulated }),
    }),
  simulateSensors: (buildingId: number) =>
    request<any>(`/api/sensors/simulate/${buildingId}`, { method: 'POST' }),

  // Analytics & Reports
  getOverview: (buildingId: number) => request<any>(`/api/analytics/overview?building_id=${buildingId}`),
  getAlgorithmComparison: (buildingId: number) => request<any>(`/api/analytics/algorithms?building_id=${buildingId}`),
  getReports: (buildingId: number) => request<any>(`/api/analytics/reports?building_id=${buildingId}`),
  getNotifications: (buildingId?: number) =>
    request<any[]>(`/api/analytics/notifications${buildingId ? `?building_id=${buildingId}` : ''}`),
  markNotificationRead: (id: number) =>
    request<any>(`/api/analytics/notifications/${id}/read`, { method: 'POST' }),
  getAuditLogs: () => request<any[]>('/api/analytics/audit-logs'),
  downloadCsvUrl: (buildingId: number) => `${API_BASE}/api/analytics/reports/${buildingId}/csv`,
  downloadPdfUrl: (buildingId: number) => `${API_BASE}/api/analytics/reports/${buildingId}/pdf`,

  // AI
  predictRisk: (payload: any) =>
    request<any>('/api/ai/predict-risk', { method: 'POST', body: JSON.stringify(payload) }),
  getModelMetrics: () => request<any>('/api/ai/model-metrics'),
  getCrowdDensity: (buildingId: number) => request<any>(`/api/ai/crowd-density/${buildingId}`),
  recommendRoute: (payload: any) =>
    request<any>('/api/ai/recommend-route', { method: 'POST', body: JSON.stringify(payload) }),
  askAssistant: (buildingId: number, question: string) =>
    request<any>('/api/ai/assistant', {
      method: 'POST',
      body: JSON.stringify({ building_id: buildingId, question }),
    }),

  // Settings
  getSettings: () => request<Record<string, any>>('/api/settings'),
  updateSetting: (key: string, config_value: any) =>
    request<any>(`/api/settings/${key}`, {
      method: 'PUT',
      body: JSON.stringify({ config_value }),
    }),
};
