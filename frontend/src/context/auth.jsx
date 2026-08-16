import { createContext, useContext, useEffect, useState } from "react";
import { api, clearToken, getToken } from "../lib/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  // Only "loading" if there's a token to verify — with no token we already
  // know the answer, so nothing has to be set from inside the effect.
  const [loading, setLoading] = useState(() => Boolean(getToken()));

  useEffect(() => {
    if (!getToken()) return;
    api
      .me()
      .then(setUser)
      .catch(() => clearToken())
      .finally(() => setLoading(false));
  }, []);

  const value = {
    user,
    loading,
    isStaff: user?.role === "agent" || user?.role === "admin",
    isAdmin: user?.role === "admin",
    signIn: async (email, password) => {
      await api.login(email, password);
      setUser(await api.me());
    },
    signUp: async (email, name, password) => {
      await api.register(email, name, password);
      setUser(await api.me());
    },
    signOut: () => {
      clearToken();
      setUser(null);
    },
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
