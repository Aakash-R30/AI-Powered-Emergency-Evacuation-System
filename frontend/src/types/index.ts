export interface User {
  id: number;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface GridCell {
  row: number;
  col: number;
  cell_type: 'walkable' | 'wall' | 'obstacle' | 'exit' | 'stairs' | 'elevator';
  risk_score: number;
  crowd_count: number;
  is_blocked: boolean;
  connector_target_floor?: number | null;
}

export interface FloorData {
  id: number;
  floor_number: number;
  name: string;
  rows: number;
  cols: number;
  cells: GridCell[];
}

export interface ExitInfo {
  id: number;
  floor_id: number;
  name: string;
  row: number;
  col: number;
  capacity: number;
  current_load: number;
  is_accessible: boolean;
  is_blocked: boolean;
  status: string;
  assembly_point_id?: number | null;
}

export interface AssemblyPoint {
  id: number;
  name: string;
  capacity: number;
  current_count: number;
  zone_label: string;
  notes: string;
}

export interface RouteStep {
  floor_id: number;
  floor_number: number;
  row: number;
  col: number;
  cell_type: string;
  risk: number;
}

export interface RouteInfo {
  id: number;
  algorithm: string;
  exit_id: number | null;
  distance: number;
  estimated_time: number;
  total_risk: number;
  nodes_explored: number;
  execution_time_ms: number;
  path: RouteStep[];
  alternative_path?: RouteStep[] | null;
}

export interface PersonInfo {
  id: number;
  floor_id: number;
  person_code: string;
  name: string;
  mobility_category: string;
  assistance_required: boolean;
  medical_notes: string;
  priority_tier: number;
  priority_score: number;
  priority_override?: number | null;
  row: number;
  col: number;
  evacuation_status: string;
  assigned_exit_id?: number | null;
  estimated_evac_time: number;
  qr_token: string;
  checked_in_at?: string | null;
  route?: RouteInfo | null;
}

export interface HazardAffectedCell {
  row: number;
  col: number;
  intensity: number;
}

export interface HazardInfo {
  id: number;
  floor_id: number;
  hazard_type: 'fire' | 'flood' | 'earthquake' | 'gas_leakage' | 'blackout' | 'chemical_spill';
  severity: 'low' | 'medium' | 'high' | 'critical';
  weight: number;
  intensity: number;
  spread_radius: number;
  propagation_rate: number;
  origin_row: number;
  origin_col: number;
  affected_cells: HazardAffectedCell[];
  risk_score: number;
  is_simulated: boolean;
  is_active: boolean;
}

export interface SensorInfo {
  id: number;
  floor_id: number;
  sensor_code: string;
  sensor_type: 'smoke' | 'temperature' | 'gas' | 'water_level' | 'motion';
  row: number;
  col: number;
  unit: string;
  threshold: number;
  status: 'online' | 'alert' | 'offline';
  last_reading: number;
}

export interface BuildingSummary {
  id: number;
  name: string;
  code: string;
  building_type: string;
  address: string;
  description: string;
  grid_rows: number;
  grid_cols: number;
  num_floors: number;
  people_count: number;
  evacuated_count: number;
  active_hazards: number;
  open_exits: number;
}

export interface BuildingDetail {
  id: number;
  name: string;
  code: string;
  building_type: string;
  address: string;
  description: string;
  grid_rows: number;
  grid_cols: number;
  num_floors: number;
  floors: FloorData[];
  exits: ExitInfo[];
  assembly_points: AssemblyPoint[];
  people: PersonInfo[];
  hazards: HazardInfo[];
  sensors: SensorInfo[];
}

export interface NotificationItem {
  id: number;
  building_id: number | null;
  severity: 'info' | 'warning' | 'critical' | 'safe';
  title: string;
  message: string;
  source: string;
  is_read: boolean;
  created_at: string;
}

export interface AnalyticsOverview {
  building_id: number;
  building_name: string;
  total_people: number;
  evacuated_people: number;
  remaining_people: number;
  completion_percentage: number;
  average_estimated_time: number;
  active_hazards_count: number;
  safe_exits_count: number;
  blocked_exits_count: number;
  performance_score: number;
  session_status: string;
  priority_breakdown: Record<string, number>;
  exit_utilization: {
    name: string;
    current_load: number;
    capacity: number;
    status: string;
    utilization_pct: number;
  }[];
  hazard_impact: {
    id: number;
    type: string;
    severity: string;
    risk_score: number;
    affected_cells: number;
    is_simulated: boolean;
  }[];
}
