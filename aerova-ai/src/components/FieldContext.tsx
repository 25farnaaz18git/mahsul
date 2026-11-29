import { createContext, useContext } from "react";
import type { Profile, Farm } from "../services/models";
export const FieldContext = createContext<{
  profile: Profile;
  farms: Farm[];
  farm: Farm | undefined;
  selectFarm: (id: string) => void;
} | null>(null);
export const useFieldContext = () => useContext(FieldContext)!;
