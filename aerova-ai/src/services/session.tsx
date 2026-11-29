import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { initializeApp } from "firebase/app";
import { getAuth, onAuthStateChanged, signOut, type User } from "firebase/auth";
import { useQueryClient } from "@tanstack/react-query";
import { webConfig } from "./firebase-web";
export const auth = getAuth(initializeApp(webConfig));
const Session = createContext<{ user: User | null; pending: boolean }>({
  user: null,
  pending: !!auth,
});
export function SessionProvider({ children }: { children: ReactNode }) {
  const [s, set] = useState<{ user: User | null; pending: boolean }>({
      user: null,
      pending: !!auth,
    }),
    cache = useQueryClient();
  useEffect(() => {
    if (auth)
      return onAuthStateChanged(
        auth,
        (user) => {
          cache.clear();
          set({ user, pending: false });
        },
        () => {
          cache.clear();
          set({ user: null, pending: false });
        },
      );
  }, [cache]);
  return <Session.Provider value={s}>{children}</Session.Provider>;
}
export const useSession = () => useContext(Session);
export const logout = async () => {
  if (auth) await signOut(auth);
};
