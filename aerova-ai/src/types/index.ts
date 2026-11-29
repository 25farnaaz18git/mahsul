export type SensorId =
  | "ph"
  | "ec"
  | "waterTemp"
  | "airTemp"
  | "rh"
  | "do"
  | "level"
  | "flow"
  | "light";
export type Values = Record<SensorId, number>;
export interface Sensor {
  id: SensorId;
  name: string;
  short: string;
  unit: string;
  min: number;
  max: number;
  digits: number;
}
