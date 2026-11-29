import {
  LayoutDashboard,
  Warehouse,
  MapPinned,
  Sprout,
  ShieldCheck,
  ChartNoAxesCombined,
  Droplets,
  FlaskConical,
  Calculator,
  AudioLines,
  Users,
  Bell,
  SlidersHorizontal,
  Database,
  Box,
  ChartSpline,
  FileText,
  Building2,
  Globe2,
} from "lucide-react";
export const navigation = [
  ["dashboard", "Dashboard", LayoutDashboard],
  ["farms", "Farm management", Warehouse],
  ["hydrotwin", "HydroTwin", Box],
  ["geosense", "GeoSense AI", MapPinned],
  ["growthsense", "GrowthSense AI", Sprout],
  ["cropguard", "CropGuard AI", ShieldCheck],
  ["yield", "YieldSense AI", ChartNoAxesCombined],
  ["optimizer", "AquaOptimizer", Droplets],
  ["farmlab", "FarmLab", FlaskConical],
  ["roi", "ROI planner", Calculator],
  ["copilot", "AgriCopilot", AudioLines],
  ["datasets", "Data entry", Database],
  ["analytics", "Analytics", ChartSpline],
  ["reports", "Reports", FileText],
  ["community", "AgriConnect", Users],
  ["portfolio", "Farm portfolio", Building2],
  ["govsight", "GovSight", Globe2],
  ["alerts", "Alerts", Bell],
  ["settings", "Settings", SlidersHorizontal],
] as const;
export const aiEnginePages = [
  "geosense",
  "growthsense",
  "cropguard",
  "yield",
  "optimizer",
  "farmlab",
] as const;
export const sidebarHidden = new Set<string>([
  "growthsense",
  "cropguard",
  "yield",
  "optimizer",
  "farmlab",
]);
export function allowed(role: string, p: string, count: number) {
  if (p === "govsight") return role === "government";
  if (role === "government") return ["dashboard", "settings"].includes(p);
  if (p === "portfolio")
    return role === "enterprise" || role === "farm_owner" || count > 1;
  if (p === "community") return role === "farmer";
  return [
    "farmer",
    "administrator",
    "researcher",
    "enterprise",
    "farm_owner",
  ].includes(role);
}
