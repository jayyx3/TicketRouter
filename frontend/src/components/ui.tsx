import { useState } from "react";
import { formatTime } from "../lib/api";
import type { Incident, Tone, Urgency } from "../lib/types";

const tones: Record<Tone, string> = {
  alert: "bg-alert/12 text-alert",
  amber: "bg-amber/14 text-amber",
  good: "bg-good/13 text-good",
  plain: "bg-ink/8 text-ink",
};

export function Tag({ tone = "plain", children }: { tone?: Tone; children: React.ReactNode }) {
  return (
    <span className={`inline-block rounded-lg px-2.5 py-1 text-sm font-semibold whitespace-nowrap ${tones[tone]}`}>
      {children}
    </span>
  );
}

export function Notice({ children }: { children: React.ReactNode }) {
  return (
    <p role="alert" className="rounded-xl bg-alert/10 px-4 py-3 text-alert">
      {children}
    </p>
  );
}

export function CopyButton({ text }: { text: string }) {
  const [label, setLabel] = useState("Copy reply");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setLabel("Copied");
    } catch {
      setLabel("Copy failed");
    }
    setTimeout(() => setLabel("Copy reply"), 1800);
  };
  return (
    <button type="button" className="btn btn-quiet py-2" onClick={copy} aria-live="polite">
      {label}
    </button>
  );
}

export const urgencyTone: Record<Urgency, Tone> = { P1: "alert", P2: "amber", P3: "plain", P4: "plain" };

export const urgencyMeaning: Record<Urgency, string> = {
  P1: "Critical, business stopped",
  P2: "Major impact, hard to work around",
  P3: "Moderate impact, workaround available",
  P4: "Low impact, cosmetic or minor",
};

export function IncidentNotice({ incident }: { incident: Incident }) {
  return (
    <div role="status" className="glass border-amber/40 px-6 py-4">
      <p className="font-semibold text-amber">
        Possible outage{incident.product && ` in ${incident.product}`}: {incident.ticket_ids.length} similar tickets in the last hour
      </p>
      <p className="mt-0.5">
        Latest: "{incident.subject}". First reported {formatTime(incident.first_at)}.
      </p>
    </div>
  );
}
