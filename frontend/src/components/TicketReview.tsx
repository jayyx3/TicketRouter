import { useEffect, useState } from "react";
import { explainError, formatTime, getJson, sendJson } from "../lib/api";
import { useOptions } from "../lib/options";
import type { QueueTicket, Ticket, Urgency } from "../lib/types";
import { CopyButton, Notice, Tag, urgencyMeaning, urgencyTone } from "./ui";

/** A triaged ticket: the AI's decision, which a person can correct and approve. */
export function TicketReview({ ticket, onChange, examplesUsed = 0, showMessage = false }: {
  ticket: QueueTicket;
  onChange: (ticket: QueueTicket) => void;
  examplesUsed?: number;
  showMessage?: boolean;
}) {
  const options = useOptions();
  const [team, setTeam] = useState(ticket.team);
  const [urgency, setUrgency] = useState(ticket.urgency);
  const [category, setCategory] = useState(ticket.category);
  const [reply, setReply] = useState(ticket.reply);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const closed = ticket.status === "closed";
  const edited =
    team !== ticket.team || urgency !== ticket.urgency || category !== ticket.category || reply !== ticket.reply;

  const send = async (action: "review" | "close") => {
    setSaving(true);
    setError("");
    try {
      const body = action === "review" ? { team, urgency, category, reply } : undefined;
      onChange(await sendJson<QueueTicket>("POST", `/api/queue/${ticket.id}/${action}`, body));
    } catch (e) {
      setError(explainError(e));
    } finally {
      setSaving(false);
    }
  };

  const choice = (label: string, value: string, set: (v: string) => void, choices: string[]) => (
    <label className="block space-y-1.5">
      <span className="block font-medium">{label}</span>
      <select className="field" value={value} disabled={closed || !options} onChange={(e) => set(e.target.value)}>
        {[...new Set([value, ...choices])].map((c) => <option key={c}>{c}</option>)}
      </select>
    </label>
  );

  return (
    <div className="space-y-6">
      <div className="glass p-6 sm:p-9">
        {showMessage && (
          <div className="mb-6 border-b border-ink/10 pb-6">
            <h2 className="text-xl font-semibold">{ticket.subject}</h2>
            <p className="mt-2 max-w-[72ch] leading-relaxed whitespace-pre-line">{ticket.body}</p>
            <p className="mt-2 text-sm text-slate">
              Received {formatTime(ticket.created_at)}, added by {ticket.created_by}
            </p>
          </div>
        )}
        <p className="text-slate">Send to</p>
        <p className="mt-1 text-3xl leading-tight font-bold tracking-tight text-balance sm:text-4xl">{team}</p>
        <div className="mt-5 flex flex-wrap gap-2">
          <Tag tone={urgencyTone[urgency]}>Urgency {urgency}</Tag>
          <Tag>{category}</Tag>
          <Tag>{ticket.ai.product_area}</Tag>
          {ticket.ai.known_issue && <Tag tone="amber">Known issue</Tag>}
          {ticket.status !== "to_review" && <Tag tone="good">{closed ? "Closed" : "Approved"}</Tag>}
          {ticket.corrected && <Tag>Corrected by a person</Tag>}
        </div>
        <p className="mt-5 max-w-[68ch] leading-relaxed">{ticket.ai.reasoning}</p>
        {ticket.ai.precedent ? (
          <p className="mt-3 text-sm text-slate">
            Team and category follow what {ticket.ai.precedent.reviewed_by} decided for the same issue
            {ticket.ai.precedent.model_team !== ticket.ai.recommended_team &&
              `. The AI alone would have chosen ${ticket.ai.precedent.model_team}`}.
          </p>
        ) : (
          examplesUsed > 0 && (
            <p className="mt-3 text-sm text-slate">
              The AI was shown {examplesUsed} related {examplesUsed === 1 ? "ticket" : "tickets"} your team has reviewed.
            </p>
          )
        )}
      </div>

      <div className="glass p-6 sm:p-7">
        <h3 className="text-lg font-semibold">Review</h3>
        {ticket.status === "to_review" && ticket.flags.length > 0 && (
          <p className="mt-2 text-amber">
            <span className="font-semibold">Check this one closely:</span> {ticket.flags.join(", ").toLowerCase()}.
          </p>
        )}
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          {choice("Team", team, setTeam, options?.teams ?? [])}
          {choice("Urgency", urgency, (v) => setUrgency(v as Urgency), options?.urgencies ?? [])}
          {choice("Category", category, setCategory, options?.categories ?? [])}
        </div>
        <p className="mt-2 text-sm text-slate">{urgency}: {urgencyMeaning[urgency].toLowerCase()}</p>
        <div className="mt-5 flex items-center justify-between gap-4">
          <label htmlFor={`reply-${ticket.id}`} className="font-medium">Reply to the customer</label>
          <CopyButton text={reply} />
        </div>
        <textarea
          id={`reply-${ticket.id}`}
          className="field mt-3 min-h-48 resize-y leading-relaxed"
          maxLength={10000}
          readOnly={closed}
          value={reply}
          onChange={(e) => setReply(e.target.value)}
        />
        {error && <div className="mt-4"><Notice>{error}</Notice></div>}
        <div className="mt-5 flex flex-wrap items-center gap-3">
          {(ticket.status === "to_review" || (edited && !closed)) && (
            <button type="button" className="btn btn-main" disabled={saving || !reply.trim()} onClick={() => send("review")}>
              {ticket.status === "approved" ? "Save changes" : edited ? "Approve with changes" : "Approve"}
            </button>
          )}
          {ticket.status === "approved" && !edited && (
            <button type="button" className="btn btn-quiet" disabled={saving} onClick={() => send("close")}>Close ticket</button>
          )}
          {ticket.reviewed_by && ticket.reviewed_at && (
            <p className="text-sm text-slate">Approved by {ticket.reviewed_by}, {formatTime(ticket.reviewed_at)}</p>
          )}
        </div>
      </div>

      <Evidence ticket={ticket} />
    </div>
  );
}

function Evidence({ ticket }: { ticket: QueueTicket }) {
  const { similar_tickets: similar, knowledge_base_match: article } = ticket.ai;
  const [past, setPast] = useState<Record<string, Ticket>>({});
  const ids = similar.map((t) => t.ticket_id).join(",");

  useEffect(() => {
    if (!ids) return;
    getJson<Ticket[]>(`/api/tickets?ids=${ids}`)
      .then((list) => setPast(Object.fromEntries(list.map((t) => [t.ticket_id, t]))))
      .catch(() => {}); // Subjects are extra detail; the list still shows IDs.
  }, [ids]);

  return (
    <div className="grid items-start gap-8 px-2 xl:grid-cols-2">
      <div>
        <h3 className="text-lg font-semibold">Similar past tickets</h3>
        {similar.length === 0 && <p className="mt-2 text-slate">No close matches were found.</p>}
        <ul className="mt-2 divide-y divide-ink/12">
          {similar.map((t) => (
            <li key={t.ticket_id}>
              <details className="py-3">
                <summary className="font-medium marker:text-slate">
                  {past[t.ticket_id]?.subject ?? t.ticket_id}
                  <span className="mt-1 flex flex-wrap gap-x-4 pl-4 text-sm font-normal text-slate">
                    <span>{t.ticket_id}</span>
                    {t.urgency && <span>{t.urgency}</span>}
                    {t.status && <span>{t.status}</span>}
                  </span>
                </summary>
                <p className="mt-2 pl-4 leading-relaxed whitespace-pre-line text-slate">
                  {past[t.ticket_id]?.body ?? "The full ticket couldn't be loaded."}
                </p>
              </details>
            </li>
          ))}
        </ul>
      </div>
      {article && (
        <div>
          <h3 className="text-lg font-semibold">Matching help article</h3>
          <p className="mt-2 font-medium">{article.section ?? article.source}</p>
          {article.excerpt && (
            <p className="mt-1 line-clamp-6 leading-relaxed whitespace-pre-line text-slate">{article.excerpt}</p>
          )}
        </div>
      )}
    </div>
  );
}
