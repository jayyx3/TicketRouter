import { useEffect, useState } from "react";
import { Notice } from "../components/ui";
import { explainError, sendJson } from "../lib/api";

const problems: Record<string, string> = {
  cancelled: "Google sign-in was cancelled.",
  expired: "That sign-in attempt expired. Start again.",
  failed: "Google sign-in didn't work. Try again, and check the server log if it keeps failing.",
  not_allowed: "That Google account isn't allowed here. Ask the owner to add its address, or use another account.",
  not_set_up: "Google sign-in isn't set up on this server yet.",
};

type Props = { missing: string[]; demo: boolean; onDemo: () => void };

export default function SignIn({ missing, demo, onDemo }: Props) {
  const [starting, setStarting] = useState(false);
  const [problem, setProblem] = useState<string | undefined>(() => problems[new URLSearchParams(location.search).get("signin") ?? ""]);

  // Drop the message from the address, so a reload doesn't repeat it.
  useEffect(() => {
    if (location.search) history.replaceState(null, "", location.pathname + location.hash);
  }, []);

  const startDemo = async () => {
    setStarting(true);
    setProblem(undefined);
    try {
      await sendJson("POST", "/api/auth/demo");
      onDemo();
    } catch (e) {
      setProblem(explainError(e));
      setStarting(false);
    }
  };

  return (
    <main className="grid min-h-dvh place-items-center p-4">
      <div className="glass w-full max-w-md space-y-6 p-8 sm:p-10">
        <div>
          <p className="text-xl font-bold tracking-tight text-petrol">TicketRouter</p>
          <h1 className="mt-5 text-3xl font-bold tracking-tight">Sign in</h1>
          <p className="mt-2 text-slate">Triage support tickets, review them and see what needs attention.</p>
        </div>
        {problem && <Notice>{problem}</Notice>}
        {missing.length > 0 ? (
          <div className="rounded-xl bg-amber/12 px-4 py-3">
            <p className="font-semibold text-amber">Google sign-in needs setting up</p>
            <p className="mt-1">Add these to the .env file, then restart the server. The README explains how.</p>
            <ul className="mt-2 list-disc pl-5 font-medium">
              {missing.map((name) => <li key={name}>{name}</li>)}
            </ul>
          </div>
        ) : (
          <a
            href="/api/auth/login"
            className="flex items-center justify-center gap-3 rounded-[.9rem] border border-[#747775] bg-white px-5 py-3 font-semibold text-[#1f1f1f] shadow-sm transition-colors hover:bg-[#f4f8f8]"
          >
            <svg viewBox="0 0 48 48" className="size-5" aria-hidden>
              <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
              <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
              <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
              <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
            </svg>
            Sign in with Google
          </a>
        )}
        {demo && (
          <div className="space-y-3 border-t border-ink/10 pt-6">
            <button type="button" className="btn btn-main w-full" disabled={starting} onClick={startDemo}>
              Try the demo
            </button>
            <p className="text-sm text-slate">No account needed. It has sample tickets and 5 AI runs for you to try.</p>
          </div>
        )}
      </div>
    </main>
  );
}
