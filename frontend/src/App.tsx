import { useCallback, useEffect, useState } from "react";
import { getJson, sendJson, signedOut } from "./lib/api";
import Accounts from "./pages/Accounts";
import Labelling from "./pages/Labelling";
import Queue from "./pages/Queue";
import SignIn from "./pages/SignIn";
import Triage from "./pages/Triage";

const allViews = [
  { hash: "#/triage", label: "Triage" },
  { hash: "#/queue", label: "Queue" },
  { hash: "#/accounts", label: "Accounts" },
  { hash: "#/labels", label: "Label tickets" },
];

type Health = "starting" | "ready" | "failed" | "offline";
const healthText: Record<Health, string> = {
  starting: "Agent starting",
  ready: "Agent ready",
  failed: "Agent failed to start",
  offline: "Backend offline",
};

type Session = { email: string | null; demo: boolean; demo_available: boolean; missing_settings: string[] };

export default function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [offline, setOffline] = useState(false);

  const loadSession = useCallback(() => {
    getJson<Session>("/api/auth/me").then(
      (s) => {
        setSession(s);
        setOffline(false);
      },
      () => {
        setOffline(true);
        setTimeout(loadSession, 3000);
      },
    );
  }, []);

  useEffect(() => {
    loadSession();
    signedOut.addEventListener("signout", loadSession);
    return () => signedOut.removeEventListener("signout", loadSession);
  }, [loadSession]);

  const signOut = async () => {
    await sendJson("POST", "/api/auth/logout").catch(() => {});
    loadSession();
  };

  return (
    <>
      <div className="scene" aria-hidden />
      {session?.email ? (
        <Workspace key={session.email} email={session.email} demo={session.demo} onSignOut={signOut} />
      ) : session ? (
        <SignIn missing={session.missing_settings} demo={session.demo_available} onDemo={loadSession} />
      ) : (
        offline && (
          <p className="grid min-h-dvh place-items-center p-6 text-center text-slate" role="status">
            The backend can't be reached. Start the Python server and this page will connect.
          </p>
        )
      )}
    </>
  );
}

function Workspace({ email, demo, onSignOut }: { email: string; demo: boolean; onSignOut: () => void }) {
  const views = demo ? allViews.filter((v) => v.hash !== "#/labels") : allViews;
  const [hash, setHash] = useState(location.hash);
  const [health, setHealth] = useState<Health>("starting");
  const current = views.find((v) => v.hash === hash)?.hash ?? views[0].hash;

  useEffect(() => {
    const update = () => setHash(location.hash);
    addEventListener("hashchange", update);
    return () => removeEventListener("hashchange", update);
  }, []);

  useEffect(() => {
    let timer: number;
    let stopped = false;
    const check = async () => {
      let next: Health;
      try {
        const h = await getJson<{ status: string; initialization_error: string | null }>("/api/health");
        next = h.initialization_error ? "failed" : h.status === "ready" ? "ready" : "starting";
      } catch {
        next = "offline";
      }
      if (stopped) return;
      setHealth(next);
      timer = window.setTimeout(check, next === "ready" ? 30000 : 3000);
    };
    check();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, []);

  const view = (target: string, page: React.ReactNode) => <div hidden={current !== target}>{page}</div>;

  return (
    <div className="mx-auto max-w-[88rem] px-4 pt-4 pb-16 sm:px-8">
      <header className="glass top-4 z-20 flex flex-wrap items-center gap-x-8 gap-y-2 rounded-2xl px-5 py-3 md:sticky">
        <span className="text-xl font-bold tracking-tight">TicketRouter</span>
        <nav className="-mx-2 flex flex-wrap gap-1" aria-label="Main">
          {views.map((v) => (
            <a
              key={v.hash}
              href={v.hash}
              aria-current={v.hash === current ? "page" : undefined}
              className="rounded-xl px-3 py-2 font-medium text-slate transition-colors hover:text-ink aria-[current]:bg-white/75 aria-[current]:text-ink aria-[current]:shadow-sm sm:px-4"
            >
              {v.label}
            </a>
          ))}
        </nav>
        <div className="flex items-center gap-5 text-sm text-slate md:ml-auto">
          <span className="flex items-center gap-2" role="status">
            <span
              className={`size-2 rounded-full ${health === "ready" ? "bg-good" : health === "starting" ? "pulse-dot bg-amber" : "bg-alert"}`}
            />
            {healthText[health]}
          </span>
          <button
            type="button"
            title={`Signed in as ${email}`}
            className="font-medium text-ink underline decoration-ink/30 underline-offset-4 hover:decoration-ink"
            onClick={onSignOut}
          >
            {demo ? "Leave demo" : "Sign out"}
          </button>
        </div>
      </header>
      {/* Views stay mounted so work is kept when switching. */}
      <main className="pt-8">
        {demo && (
          <p className="mb-6 px-2 text-slate">
            You're in the demo. Your tickets are visible only to you and are deleted after a day, so please don't enter
            real customer data.
          </p>
        )}
        {view("#/triage", <Triage />)}
        {view("#/queue", <Queue active={current === "#/queue"} />)}
        {view("#/accounts", <Accounts />)}
        {!demo && view("#/labels", <Labelling active={current === "#/labels"} />)}
      </main>
    </div>
  );
}
