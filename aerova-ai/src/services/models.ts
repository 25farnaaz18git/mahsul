export interface Profile {
  id: string;
  full_name: string | null;
  email: string;
  role: string;
  preferred_language: string;
}
export interface Farm {
  id: string;
  name: string;
  country: string;
  city: string | null;
  region: string | null;
  system_type: string;
  system_subtype?: string;
  area_m2: number | null;
  currency: string;
}
export interface Cycle {
  id: string;
  crop: string;
  cultivar: string | null;
  zone_id: string | null;
  plant_count: number | null;
  planted_at: string | null;
  status: string;
  user_confirmed_stage: string | null;
}
export interface Observation {
  id: string;
  cycle_id: string | null;
  zone_id: string | null;
  parameter: string;
  value_num: number | null;
  value_text: string | null;
  unit: string;
  observed_at: string;
  source_type: string;
  quality_state: string;
  data_mode: string;
}
export interface Analysis {
  as_of?: string;
  status?: string;
  health?: { score: number | null; coverage_pct: number; status: string };
  resources?: {
    freshwater_in_l: number | null;
    water_l_per_kg: number | null;
    nutrient_product_g: number | null;
  };
  yield?: {
    projected_total_fresh_kg?: number | null;
    biomass_value?: number;
    biomass_unit?: string;
  };
  regional_context?: unknown;
  diagnostic?: unknown;
  forecasts?: unknown;
}
export const metrics = [
  ["ph", "Solution pH", "pH"],
  ["ec", "Electrical conductivity", "mS/cm"],
  ["water_temp", "Solution temperature", "Â°C"],
  ["air_temp", "Air temperature", "Â°C"],
  ["humidity", "Humidity", "%"],
  ["dissolved_oxygen", "Dissolved oxygen", "mg/L"],
  ["head_width_mm", "Head width", "mm"],
  ["longest_leaf_mm", "Longest leaf", "mm"],
  ["leaf_number", "Leaf count", ""],
] as const;
