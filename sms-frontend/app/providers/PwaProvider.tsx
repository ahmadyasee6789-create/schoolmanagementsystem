"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";

type InstallPrompt = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: "accepted" | "dismissed" }> };
type PwaState = { canInstall: boolean; installed: boolean; install: () => Promise<void> };

const PwaContext = createContext<PwaState>({ canInstall: false, installed: false, install: async () => {} });
export const usePwa = () => useContext(PwaContext);

export function PwaProvider({ children }: { children: React.ReactNode }) {
  const [prompt, setPrompt] = useState<InstallPrompt | null>(null);
  const [installed, setInstalled] = useState(false);
  const [ios, setIos] = useState(false);
  const [instructions, setInstructions] = useState(false);
  const [online, setOnline] = useState(true);
  const [waiting, setWaiting] = useState<ServiceWorker | null>(null);
  const reloadOnChange = useRef(false);

  useEffect(() => {
    const standalone = window.matchMedia("(display-mode: standalone)");
    const updateDisplay = () => setInstalled(standalone.matches || Boolean((navigator as Navigator & { standalone?: boolean }).standalone));
    const updateOnline = () => setOnline(navigator.onLine);
    const onPrompt = (event: Event) => { event.preventDefault(); setPrompt(event as InstallPrompt); };
    const onInstalled = () => { setPrompt(null); setInstalled(true); setInstructions(false); };
    const initialState = window.setTimeout(() => {
      updateDisplay();
      updateOnline();
      setIos(/iPad|iPhone|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1));
    }, 0);
    standalone.addEventListener("change", updateDisplay);
    window.addEventListener("online", updateOnline);
    window.addEventListener("offline", updateOnline);
    window.addEventListener("beforeinstallprompt", onPrompt);
    window.addEventListener("appinstalled", onInstalled);
    return () => {
      window.clearTimeout(initialState);
      standalone.removeEventListener("change", updateDisplay);
      window.removeEventListener("online", updateOnline);
      window.removeEventListener("offline", updateOnline);
      window.removeEventListener("beforeinstallprompt", onPrompt);
      window.removeEventListener("appinstalled", onInstalled);
    };
  }, []);

  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !("serviceWorker" in navigator)) return;
    let disposed = false;
    let registration: ServiceWorkerRegistration | undefined;
    const onControllerChange = () => { if (reloadOnChange.current) window.location.reload(); };
    navigator.serviceWorker.addEventListener("controllerchange", onControllerChange);
    const onVisible = () => { if (document.visibilityState === "visible") void registration?.update(); };
    document.addEventListener("visibilitychange", onVisible);

    void navigator.serviceWorker.register(`/sw.js?v=${encodeURIComponent(process.env.NEXT_PUBLIC_SCHOOLIX_BUILD || "v1")}`, { scope: "/", updateViaCache: "none" })
      .then((reg) => {
        if (disposed) return;
        registration = reg;
        if (reg.waiting && navigator.serviceWorker.controller) setWaiting(reg.waiting);
        const watchInstalling = () => {
          const worker = reg.installing;
          worker?.addEventListener("statechange", () => {
            if (worker.state === "installed" && navigator.serviceWorker.controller) setWaiting(worker);
          });
        };
        reg.addEventListener("updatefound", watchInstalling);
        if (reg.installing) watchInstalling();
      }).catch(() => { /* Installation remains available when worker registration fails. */ });
    return () => {
      disposed = true;
      navigator.serviceWorker.removeEventListener("controllerchange", onControllerChange);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, []);

  const install = useCallback(async () => {
    if (installed) return;
    if (prompt) {
      await prompt.prompt();
      await prompt.userChoice;
      setPrompt(null);
    } else {
      setInstructions(true);
    }
  }, [installed, prompt]);

  const retry = async () => {
    try {
      const response = await fetch(`/favicon.ico?connection-check=${Date.now()}`, { cache: "no-store" });
      if (response.ok) { setOnline(true); window.location.reload(); }
    } catch { setOnline(false); }
  };

  return <PwaContext.Provider value={{ canInstall: !installed && (Boolean(prompt) || ios), installed, install }}>
    {children}
    {!online && <div role="status" className="fixed inset-x-3 bottom-3 z-[100] mx-auto flex max-w-lg items-center justify-between gap-3 rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950 shadow-lg dark:border-amber-700 dark:bg-amber-950 dark:text-amber-100">
      <span>You’re offline. School records and changes need a connection.</span>
      <button type="button" onClick={() => void retry()} className="shrink-0 rounded-lg border border-current px-3 py-2 font-semibold">Retry</button>
    </div>}
    {waiting && online && <div role="status" className="fixed inset-x-3 bottom-3 z-[100] mx-auto flex max-w-lg items-center justify-between gap-3 rounded-xl border border-brand-decor bg-dialog p-3 text-sm text-foreground shadow-lg">
      <span>A Schoolix update is ready. Save your work before updating.</span>
      <button type="button" onClick={() => { reloadOnChange.current = true; waiting.postMessage({ type: "SKIP_WAITING" }); }} className="shrink-0 rounded-lg bg-brand-action px-3 py-2 font-semibold text-brand-on-action hover:bg-brand-action-hover">Update App</button>
    </div>}
    {instructions && <div className="fixed inset-0 z-[110] grid place-items-center bg-black/50 p-4" onClick={() => setInstructions(false)}>
      <section role="dialog" aria-modal="true" aria-label="Install Schoolix" onClick={(event) => event.stopPropagation()} className="w-full max-w-sm rounded-2xl bg-dialog p-6 text-foreground shadow-xl">
        <h2 className="text-lg font-bold">Install Schoolix</h2>
        <p className="mt-3 text-sm leading-6 text-secondary">{ios ? "In Safari, tap Share, then Add to Home Screen." : "Open your browser menu and choose Install App or Add to Home Screen."}</p>
        <button type="button" onClick={() => setInstructions(false)} className="mt-5 min-h-11 rounded-lg bg-brand-action px-4 font-semibold text-brand-on-action hover:bg-brand-action-hover">Got it</button>
      </section>
    </div>}
  </PwaContext.Provider>;
}
