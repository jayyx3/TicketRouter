import { useCallback, useEffect, useState } from "react";
import { TicketReview } from "../components/TicketReview";
import { IncidentNotice, Notice, Tag, urgencyTone } from "../components/ui";
import { explainError, formatTime, getJson } from "../lib/api";
import type { Incident, QueueTicket } from "../lib/types";

const tabs: { status: QueueTicket["status"]; label: string; empty: string }[] = [
  { status: "to_review", label: "To review", empty: "Nothing to review. Triage a ticket and it will appear here." },
  { status: "approved", label: "Approved", empty: "No approved tickets are open." },
  { status: "closed", label: "Closed", empty: "No tickets have been closed yet." },
];

export default function Queue({ active }: { active: boolean }) {
  const [tickets, setTickets] = useState<QueueTicket[] | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [status, setStatus] = useState<QueueTicket["status"]>("to_review");
  const [team, setTeam] = useState("");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const queue = await getJson<{ tickets: QueueTicket[]; incidents: Incident[] }>("/api/queue");
      setTickets(queue.tickets);
      setIncidents(queue.incidents);
      setError("");
    } catch (e) {
      setError(explainError(e));
    }
  }, []);

  useEffect(() => {
    if (!active) return;
    load();
    const timer = setInterval(load, 20000);
    return () => clearInterval(timer);
  }, [active, load]);

  const all = tickets ?? [];
  const inTab = all.filter((t) => t.status === status);
  const teams = [...new Set(inTab.map((t) => t.team))].sort();
  const visible = inTab.filter((t) => !team || t.team === team);
  // Keep showing a ticket that was just approved or closed, until another is picked.
  const selected = all.find((t) => t.id === selectedId) ?? visible[0];

  const pickTab = (next: QueueTicket["status"]) => {
    setStatus(next);
    setTeam("");
    setSelectedId(null);
  };

  return (
    <div className="space-y-6">
      {error && <Notice>{error}</Notice>}
      {incidents.map((i) => <IncidentNotice key={i.ticket_ids.join()} incident={i} />)}
      <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,24rem)_minmax(0,1fr)] lg:gap-10">
        <aside className="glass p-4 lg:sticky lg:top-28">
          <h1 className="px-2 pt-1 text-2xl font-bold tracking-tight">Queue</h1>
          <div className="mt-4 flex gap-1" role="group" aria-label="Ticket status">
            {tabs.map((t) => (
              <button
                key={t.status}
                type="button"
                aria-pressed={t.status === status}
                onClick={() => pickTab(t.status)}
                className="flex-1 rounded-xl px-2 py-2 text-sm font-medium text-slate transition-colors hover:text-ink aria-pressed:bg-white/80 aria-pressed:text-ink aria-pressed:shadow-sm"
              >
                {t.label} {all.filter((x) => x.status === t.status).length}
              </button>
            ))}
          </div>
          <select className="field mt-3" aria-label="Team" value={team} onChange={(e) => setTeam(e.target.value)}>
            <option value="">All teams</option>
            {teams.map((t) => <option key={t}>{t}</option>)}
          </select>
          <ul className="mt-3 max-h-72 space-y-1 overflow-y-auto p-1 lg:max-h-[calc(100dvh-23rem)]">
            {visible.map((t) => (
              <li key={t.id}>
                <button
                  type="button"
                  aria-pressed={t.id === selected?.id}
                  onClick={() => setSelectedId(t.id)}
                  className="w-full rounded-xl px-3 py-2.5 text-left transition-colors hover:bg-white/45 aria-pressed:bg-white/80 aria-pressed:shadow-sm"
                >
                  <span className="flex items-start justify-between gap-3">
                    <span className="line-clamp-2 font-medium">{t.subject}</span>
                    <Tag tone={urgencyTone[t.urgency]}>{t.urgency}</Tag>
                  </span>
                  <span className="mt-1 flex flex-wrap justify-between gap-x-3 text-sm text-slate">
                    <span>{t.team}</span>
                    <span>{formatTime(t.created_at)}</span>
                  </span>
                  {t.status === "to_review" && t.flags.length > 0 && (
                    <span className="mt-0.5 block text-sm text-amber">{t.flags.join(", ")}</span>
                  )}
                </button>
              </li>
            ))}
          </ul>
          {tickets && visible.length === 0 && (
            <p className="px-3 pb-3 text-slate">{tabs.find((t) => t.status === status)!.empty}</p>
          )}
        </aside>
        {selected && (
          <section aria-label={selected.subject}>
            <TicketReview
              // Start fresh when the ticket is reviewed again elsewhere.
              key={`${selected.id}-${selected.reviewed_at}`}
              ticket={selected}
              showMessage
              onChange={(next) => {
                setSelectedId(next.id);
                setTickets((list) => list!.map((t) => (t.id === next.id ? next : t)));
              }}
            />
          </section>
        )}
      </div>
    </div>
  );
}
