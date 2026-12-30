import { useEffect, useRef, useState } from "react";
import { StepDrawer, type Step } from "../components/StepDrawer";
import { Notice, Tag } from "../components/ui";
import { explainError, formatDate, formatMoney, getJson, postStream } from "../lib/api";
import type { Account, BriefResult, Tone } from "../lib/types";

const healthTone = (status: string): Tone =>
  /healthy/i.test(status) ? "good" : /risk|critical|churn/i.test(status) ? "alert" : /attention|neutral|watch/i.test(status) ? "amber" : "plain";
const severityTone = (s: string): Tone => (/high|critical/i.test(s) ? "alert" : /medium/i.test(s) ? "amber" : "plain");

const stepTitles = ["Load account and tickets", "Assess account health", "Look for churn and escalation risks", "Write the brief"];
// Progress messages come in start/finish pairs; the start of each marks the step.
const stepStarts = [/^Loading account/, /^Analyzing account/, /^Scanning tickets/, /^Generating the final/];

type Run = { step: number; result?: BriefResult; error?: string; days: number; date: string };

export default function Accounts() {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [loadError, setLoadError] = useState("");
  const [query, setQuery] = useState("");
  const [selectedId, setSelectedId] = useState("");
  const [days, setDays] = useState(90);
  const [date, setDate] = useState("");
  const [latest, setLatest] = useState("");
  const [runs, setRuns] = useState<Record<string, Run>>({});
  const [runningId, setRunningId] = useState("");
  const abort = useRef<AbortController | null>(null);

  const load = () => {
    setLoadError("");
    getJson<{ accounts: Account[]; latest_ticket_date: string }>("/api/accounts")
      .then((r) => {
        setAccounts(r.accounts);
        setSelectedId((id) => id || r.accounts[0]?.account_id || "");
        setLatest(r.latest_ticket_date);
        setDate((d) => d || r.latest_ticket_date);
      })
      .catch((e) => setLoadError(explainError(e)));
  };
  useEffect(load, []);

  const account = accounts.find((a) => a.account_id === selectedId);
  const run = runs[selectedId];
  const running = runningId !== "" && runningId === selectedId;
  const needle = query.trim().toLowerCase();
  const visible = accounts.filter((a) => `${a.company} ${a.account_id} ${a.health_status}`.toLowerCase().includes(needle));

  const writeBrief = async (event: React.FormEvent) => {
    event.preventDefault();
    const id = selectedId;
    const controller = new AbortController();
    abort.current = controller;
    const update = (patch: Partial<Run>) => setRuns((r) => ({ ...r, [id]: { ...r[id], ...patch } }));
    setRunningId(id);
    setRuns((r) => ({ ...r, [id]: { step: 0, days, date } }));
    let finished = false;
    try {
      await postStream(`/api/accounts/${id}/brief/stream`, { days, analysis_date: date }, controller.signal, ({ event, data }) => {
        const step = stepStarts.findIndex((p) => p.test(data.message ?? ""));
        if (event === "result") {
          finished = true;
          update({ result: data.data as BriefResult });
        } else if (event === "error") throw new Error(data.message);
        else if (step >= 0) update({ step });
      });
      if (!finished) throw new Error("The run ended before the brief was written. Run it again.");
    } catch (e) {
      if (controller.signal.aborted) setRuns(({ [id]: _, ...rest }) => rest);
      else update({ error: explainError(e) });
    } finally {
      setRunningId("");
    }
  };

  if (loadError)
    return (
      <div className="glass max-w-xl space-y-4 p-7">
        <Notice>{loadError}</Notice>
        <button className="btn btn-quiet" onClick={load}>Load accounts again</button>
      </div>
    );

  const steps: Step[] = stepTitles.map((title, i) => ({
    id: title,
    title,
    state: !run ? "idle" : i < run.step ? "done" : i === run.step ? "active" : "idle",
  }));

  return (
    <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,20rem)_minmax(0,1fr)] lg:gap-10">
      <aside className="glass p-4 lg:sticky lg:top-28">
        <h1 className="px-2 pt-1 text-2xl font-bold tracking-tight">Accounts</h1>
        <input
          type="search"
          className="field mt-4"
          aria-label="Search accounts"
          placeholder="Search by name, ID or health"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <ul className="mt-3 max-h-64 space-y-1 overflow-y-auto p-1 lg:max-h-[calc(100dvh-19rem)]">
          {visible.map((a) => (
            <li key={a.account_id}>
              <button
                type="button"
                aria-pressed={a.account_id === selectedId}
                onClick={() => setSelectedId(a.account_id)}
                className="flex w-full items-center justify-between gap-3 rounded-xl px-3 py-2.5 text-left transition-colors hover:bg-white/45 aria-pressed:bg-white/80 aria-pressed:shadow-sm"
              >
                <span className="min-w-0">
                  <span className="block truncate font-medium">{a.company}</span>
                  <span className="text-sm text-slate">{a.account_id}</span>
                </span>
                <Tag tone={healthTone(a.health_status)}>{a.health_status}</Tag>
              </button>
            </li>
          ))}
          {accounts.length > 0 && visible.length === 0 && (
            <li className="px-3 py-4 text-slate">No accounts match "{query}".</li>
          )}
        </ul>
      </aside>

      {account && (
        <section className="space-y-6" aria-label={account.company} aria-busy={running}>
          <Overview account={account} />

          <form onSubmit={writeBrief} className="flex flex-wrap items-end gap-4 px-2">
            <label className="space-y-1.5">
              <span className="block font-medium">Tickets from the last</span>
              <select className="field" value={days} onChange={(e) => setDays(+e.target.value)}>
                {[30, 60, 90, 180].map((d) => <option key={d} value={d}>{d} days</option>)}
              </select>
            </label>
            <label className="space-y-1.5">
              <span className="block font-medium">Up to</span>
              <input type="date" className="field" required value={date} onChange={(e) => setDate(e.target.value)} />
            </label>
            <button className="btn btn-main" disabled={runningId !== ""}>
              {running ? "Writing brief" : run?.result ? "Write brief again" : "Write brief"}
            </button>
            {running && (
              <button type="button" className="btn btn-quiet" onClick={() => abort.current?.abort()}>Stop</button>
            )}
            {latest && date > latest && (
              <p className="basis-full text-sm text-slate">The newest ticket in this dataset is from {formatDate(latest)}.</p>
            )}
          </form>

          {run?.error && <Notice>{run.error}</Notice>}
          {run?.result ? (
            <Brief run={run} result={run.result} />
          ) : (
            !run?.error && (
              <div className="max-w-3xl">
                <StepDrawer steps={steps}>
                  {running
                    ? "This usually takes under a minute."
                    : "A summary, open risks and talking points for your next review will appear here."}
                </StepDrawer>
              </div>
            )
          )}
        </section>
      )}
    </div>
  );
}

function Overview({ account: a }: { account: Account }) {
  const used = a.seats_licensed ? Math.round((a.seats_active / a.seats_licensed) * 100) : 0;
  const facts: [string, string][] = [
    ["Annual recurring revenue", formatMoney(a.arr_usd)],
    ["Renews", formatDate(a.renewal_date)],
    ["Open tickets", String(a.open_tickets)],
    ["Usage trend", a.usage_trend],
    ["NPS", a.nps_score === null ? "No score" : String(a.nps_score)],
    ["Account manager", a.tam],
    ["Main contact", `${a.primary_contact.name}, ${a.primary_contact.title}`],
    ["Products", a.products.join(", ")],
  ];
  return (
    <div className="glass p-6 sm:p-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">{a.company}</h2>
          <p className="mt-1 text-slate">{a.plan_tier} plan, {a.industry}, {a.region}</p>
        </div>
        <Tag tone={healthTone(a.health_status)}>{a.health_status}</Tag>
      </div>
      <dl className="mt-7 grid grid-cols-2 gap-x-6 gap-y-5 xl:grid-cols-4">
        {facts.map(([name, value]) => (
          <div key={name}>
            <dt className="text-sm text-slate">{name}</dt>
            <dd className="mt-0.5 font-semibold">{value}</dd>
          </div>
        ))}
      </dl>
      <div className="mt-7">
        <div className="flex justify-between text-sm">
          <span className="text-slate">Seats in use</span>
          <span className="font-semibold">
            {a.seats_active.toLocaleString("en-US")} of {a.seats_licensed.toLocaleString("en-US")} ({used}%)
          </span>
        </div>
        <div className="mt-2 h-2.5 overflow-hidden rounded-full bg-ink/10 shadow-inner">
          <div className="h-full rounded-full bg-petrol" style={{ width: `${Math.min(used, 100)}%` }} />
        </div>
      </div>
      {a.escalation_notes.length > 0 && (
        <div className="mt-7 border-t border-ink/10 pt-5">
          <h3 className="font-semibold">Escalation notes</h3>
          <ul className="mt-2 list-disc space-y-1 pl-5 marker:text-slate">
            {a.escalation_notes.map((n) => <li key={n}>{n}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}

function Brief({ run, result }: { run: Run; result: BriefResult }) {
  const { executive_summary, open_risks, recommended_talking_points } = result.brief;
  return (
    <div className="settle space-y-6">
      <div className="glass p-6 sm:p-8">
        <h3 className="text-xl font-bold tracking-tight">Summary</h3>
        <p className="mt-3 max-w-[72ch] text-lg leading-relaxed">{executive_summary.text}</p>
        <p className="mt-4 text-sm text-slate">
          Based on {result.ticket_count} {result.ticket_count === 1 ? "ticket" : "tickets"} from the {run.days} days up to {formatDate(run.date)}
        </p>
      </div>
      <div className="grid items-start gap-6 xl:grid-cols-2">
        <div className="glass p-6 sm:p-7">
          <h3 className="text-xl font-bold tracking-tight">Open risks</h3>
          {open_risks.length === 0 && <p className="mt-3 text-slate">No churn or escalation signals in these tickets.</p>}
          <ul className="mt-2 divide-y divide-ink/12">
            {open_risks.map((r, i) => (
              <li key={i} className="space-y-2 py-4">
                <div className="flex flex-wrap items-center gap-2">
                  <Tag tone={severityTone(r.severity)}>{r.severity} {r.risk_type.toLowerCase()}</Tag>
                  <span className="text-sm text-slate">{r.ticket_id}</span>
                </div>
                <blockquote className="font-medium">"{r.evidence_quote}"</blockquote>
                <p className="leading-relaxed text-slate">{r.explanation}</p>
                <p className="leading-relaxed"><span className="font-semibold">Next step:</span> {r.recommended_action}</p>
              </li>
            ))}
          </ul>
        </div>
        <div className="px-2 xl:pt-7">
          <h3 className="text-xl font-bold tracking-tight">Talking points</h3>
          <ul className="mt-2 divide-y divide-ink/12">
            {recommended_talking_points.map((p) => (
              <li key={p.topic} className="space-y-1.5 py-4">
                <p className="font-semibold">{p.topic}</p>
                <p className="leading-relaxed text-slate">{p.rationale}</p>
                <p className="leading-relaxed"><span className="font-semibold">Ask:</span> {p.suggested_question}</p>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
