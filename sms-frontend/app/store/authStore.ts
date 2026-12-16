import { create } from "zustand";
import { persist } from "zustand/middleware";
import { api } from "../lib/api";

export type WorkspaceSubscription = {
  status: "trial" | "active" | "expired" | "suspended";
  trial_end_at: string | null;
  school_name: string;
  plan: string;
  email: string;
  phone: string | null;
};

type User = {
  id: number;
  full_name: string;
  email: string;
  org_id?: number;
  org_role?: string;
  org_name?: string;
  is_superadmin?: boolean;
  must_change_password?: boolean;
};

type AuthState = {
  user: User | null;
  token: string | null;
  expiresAt: number | null;
  loading: boolean;
  hydrated: boolean;
  authReady: boolean;
  refreshToken: string | null;
  restoredSubscription: { userId: number; orgId: number | undefined; value: WorkspaceSubscription | null; fetchedAt: number } | null;

  setSession: (token: string, expiresIn: number, refreshToken: string) => void;
  clearSession: () => void;
  setToken: (token: string) => void;

  login: (email: string, password: string) => Promise<string>;
  hydrate: () => Promise<void>;
  refreshTokenRequest: () => Promise<boolean>;
  logout: () => void;
};

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      token: null,
      expiresAt: null,
      refreshToken: null,
      restoredSubscription: null,
      loading: true,
      hydrated: false,
      authReady: false,

      setSession: (token, expiresIn, refreshToken) =>
        set({
          token,
          expiresAt: Date.now() + expiresIn * 1000,
          refreshToken,
        }),

      clearSession: () =>
        set({
          token: null,
          user: null,
          expiresAt: null,
          loading: false,
          hydrated: true,
          authReady: false,
          refreshToken: null,
          restoredSubscription: null,
        }),

      setToken: (token) => set({ token }),

      login: async (email, password) => {
        set({ loading: true, restoredSubscription: null });
        try{
        const res = await api.post("/auth/login", { email, password });

        get().setSession(res.data.access_token, res.data.expires_in, res.data.refresh_token);
        if (res.data.user.org_role === "admin" && !res.data.user.must_change_password) {
          await syncEmployeeSession(res.data.access_token);
        }

        set({
              user: {
       ...res.data.user,
      org_name: res.data.user.org_name,
      is_superadmin: res.data.user.is_superadmin,},
          // user: res.data.user,
          loading: false,
          hydrated: true,
          authReady: true,
        });
        return res.data.redirect
      } catch (err){
        set({loading: false});
        throw err;
      }},

      refreshTokenRequest: async () => {
        const refreshToken = get().refreshToken;
        if (!refreshToken) return false;

        try {
          const res = await api.post("/auth/refresh", { refresh_token: refreshToken });
          get().setSession(res.data.access_token, res.data.expires_in, res.data.refresh_token);
          if (get().user?.org_role === "admin") await syncEmployeeSession(res.data.access_token);
          return true;
        } catch {
          get().clearSession();
          return false;
        }
      },

      hydrate: async () => {
        const token = get().token;

        if (!token) {
          set({ loading: false, hydrated: true, authReady: false });
          return;
        }

        try {
          const res = await api.get("/auth/me");
          set({
            user:{ ...res.data, org_name: res.data.org_name, },
            restoredSubscription: Object.hasOwn(res.data, "subscription") ? { userId: res.data.id, orgId: res.data.org_id, value: res.data.subscription, fetchedAt: Date.now() } : null,
            //
            // user: res.data,
            loading: false,
            hydrated: true,
            authReady: true,
          });
        } catch (err: any) {
          // If 401 → try refresh token
          if (err.response?.status === 401) {
            const refreshed = await get().refreshTokenRequest();
            if (refreshed) {
              // Retry /me after refresh
              const res = await api.get("/auth/me");
              set({
                user: { ...res.data, org_name: res.data.org_name, },
                restoredSubscription: Object.hasOwn(res.data, "subscription") ? { userId: res.data.id, orgId: res.data.org_id, value: res.data.subscription, fetchedAt: Date.now() } : null,
                // user: res.data,
                loading: false,
                hydrated: true,
                authReady: true,
              });
              return;
            }
          }
          get().clearSession();
        }
      },

      logout: () => {
        get().clearSession();
        localStorage.removeItem("auth-storage");
        void fetch("/api/employee-session", { method: "DELETE", keepalive: true }).catch(() => {});
      },
    }),
    {
      name: "auth-storage",
      partialize: (state) => ({
        token: state.token,
        expiresAt: state.expiresAt,
        refreshToken: state.refreshToken,
        user: state.user,
      }),
    }
  )
);

async function syncEmployeeSession(token: string) {
  await fetch("/api/employee-session", {
    method: "POST",
    headers: { Authorization: "Bearer " + token },
  }).catch(() => {});
}
