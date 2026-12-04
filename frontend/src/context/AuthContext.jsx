import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, session } from "../api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [username, setUsername] = useState(() => (session.token ? session.username : null));

  const finish = useCallback(({ token, username: name }) => {
    session.save(token, name);
    setUsername(name);
    return name;
  }, []);

  const login = useCallback(async (u, p) => finish(await api.login(u, p)), [finish]);
  const register = useCallback(async (u, p) => finish(await api.register(u, p)), [finish]);

  const logout = useCallback(() => {
    session.clear();
    setUsername(null);
  }, []);

  // The API layer fires this when the server rejects an expired token.
  useEffect(() => {
    const onLogout = () => setUsername(null);
    window.addEventListener("stocklookup:logout", onLogout);
    return () => window.removeEventListener("stocklookup:logout", onLogout);
  }, []);

  const value = useMemo(
    () => ({ username, isLoggedIn: Boolean(username), login, register, logout }),
    [username, login, register, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
