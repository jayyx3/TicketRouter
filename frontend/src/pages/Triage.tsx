import { useRef, useState } from "react";
import { StepDrawer, type Step, type StepState } from "../components/StepDrawer";
import { TicketReview } from "../components/TicketReview";
import { IncidentNotice, Notice } from "../components/ui";
import { explainError, postStream } from "../lib/api";
import type { TriageOutcome } from "../lib/types";

const examples = [
  {
    label: "Slow dashboards",
    subject: "SalesLens dashboards take over a minute to open",
    body: "Since Monday every dashboard loads for more than a minute and some stop with LEN-504. All 40 store managers use them to plan their day, and right now they have no figures. Is there a known problem?",
    product: "SalesLens",
  },
  {
    label: "Stock counts missing",
    subject: "Counts gone after we finished the stocktake",
    body: "We counted the whole warehouse last night with six scanners. This morning about 4,000 items show as not counted. The auditors come on Thursday and we can't repeat the count before then. Can you bring the numbers back?",
    product: "Stockroom",
  },
  {
    label: "Sign-in loop",
    subject: "New staff can't sign in with single sign-on",
    body: "People who joined this week are sent back to the sign-in page without an error. Everyone else is fine. We added 12 new starters and none of them can get in.",
    product: "ShopPages",
  },
];

const products = ["Stockroom", "ShipDesk", "ShopPages", "TillPoint", "SalesLens"];
const plans = ["Starter", "Professional", "Business", "Enterprise"];

const stepTitles: [string, string][] = [
  ["prepare_ticket", "Read the ticket"],
  ["retrieve", "Search past tickets and docs"],
  ["assess_evidence", "Check the evidence"],
  ["refine_query", "Search again if needed"],
  ["final_reasoning", "Choose a team and draft a reply"],
];

const empty = { subject: "", body: "", product: "", plan_tier: "" };

export default function Triage() {
  const [form, setForm] = useState(empty);
  const [states, setStates] = useState<Record<string, StepState>>({});
  const [running, setRunning] = useState(false);
  const [outcome, setOutcome] = useState<TriageOutcome | null>(null);
  const [error, setError] = useState("");
  const abort = useRef<AbortController | null>(null);
  const output = useRef<HTMLElement>(null);

  const set = (key: keyof typeof empty) => (e: { target: { value: string } }) =>
    setForm((f) => ({ ...f, [key]: e.target.value }));

  const run = async (event: React.FormEvent) => {
    event.preventDefault();
    const controller = new AbortController();
    abort.current = controller;
    setRunning(true);
    setOutcome(null);
    setError("");
    setStates({});
    // On narrow screens the steps sit below the form.
    if (innerWidth < 1024) output.current?.scrollIntoView({ behavior: "smooth" });
    let lastDone = "";
    let finished = false;

    try {
      const body = Object.fromEntries(Object.entries(form).filter(([, v]) => v.trim()));
      await postStream("/api/triage/stream", body, controller.signal, ({ event, data }) => {
        const node = data.node;
        if (event === "progress" && node && node !== lastDone) {
          setStates((s) => ({ ...s, [node]: "active" }));
        } else if (event === "node_complete" && node) {
          lastDone = node;
          setStates((s) => ({ ...s, [node]: "done" }));
        } else if (event === "result") {
          finished = true;
          setOutcome(data.data as TriageOutcome);
        } else if (event === "error") {
          throw new Error(data.message);
        }
      });
      if (!finished) throw new Error("The run ended before a decision was made. Run it again.");
    } catch (e) {
      if (!controller.signal.aborted) setError(explainError(e));
      setStates({});
    } finally {
      setRunning(false);
    }
  };

  const steps: Step[] = stepTitles.map(([id, title]) => ({
    id,
    title,
    state: states[id] ?? "idle",
    note: id === "refine_query" && !states[id] && states.final_reasoning ? "Not needed" : undefined,
  }));

  return (
    <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,26rem)_minmax(0,1fr)] lg:gap-12">
      <form onSubmit={run} className="glass space-y-5 p-6 sm:p-7">
        <h1 className="text-2xl font-bold tracking-tight">New ticket</h1>
        <label className="block space-y-1.5">
          <span className="block font-medium">Subject</span>
          <input className="field" required maxLength={300} value={form.subject} onChange={set("subject")} />
        </label>
        <label className="block space-y-1.5">
          <span className="block font-medium">Message</span>
          <textarea
            className="field min-h-44 resize-y leading-relaxed"
            required
            maxLength={10000}
            value={form.body}
            onChange={set("body")}
            placeholder="What happened, who is affected, and since when"
          />
        </label>
        <div className="grid grid-cols-2 gap-4">
          <label className="block space-y-1.5">
            <span className="block font-medium">Product</span>
            <select className="field" value={form.product} onChange={set("product")}>
              <option value="">Not given</option>
              {products.map((p) => <option key={p}>{p}</option>)}
            </select>
          </label>
          <label className="block space-y-1.5">
            <span className="block font-medium">Plan</span>
            <select className="field" value={form.plan_tier} onChange={set("plan_tier")}>
              <option value="">Not given</option>
              {plans.map((p) => <option key={p}>{p}</option>)}
            </select>
          </label>
        </div>
        <div className="flex gap-3">
          <button className="btn btn-main flex-1" disabled={running}>
            {running ? "Triaging ticket" : "Triage ticket"}
          </button>
          {running && (
            <button type="button" className="btn btn-quiet" onClick={() => abort.current?.abort()}>Stop</button>
          )}
        </div>
        {error && <div className="hidden lg:block"><Notice>{error}</Notice></div>}
        <div className="border-t border-ink/10 pt-4">
          <p className="text-sm text-slate">Start from an example</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {examples.map(({ label, ...values }) => (
              <button
                key={label}
                type="button"
                className="btn btn-quiet px-3 py-1.5 text-sm font-medium"
                disabled={running}
                onClick={() => setForm({ ...empty, ...values })}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
      </form>

      <section ref={output} className="scroll-mt-36" aria-label="Triage result" aria-busy={running}>
        {error && <div className="mb-4 lg:hidden"><Notice>{error}</Notice></div>}
        {outcome ? (
          <div className="settle space-y-6">
            {outcome.incidents
              .filter((i) => i.ticket_ids.includes(outcome.ticket.id))
              .map((i) => <IncidentNotice key={i.subject} incident={i} />)}
            <TicketReview
              key={outcome.ticket.id}
              ticket={outcome.ticket}
              examplesUsed={outcome.examples_used}
              onChange={(ticket) => setOutcome({ ...outcome, ticket })}
            />
          </div>
        ) : (
          <StepDrawer steps={steps}>
            {running
              ? "This usually takes under a minute."
              : "The team, urgency and a reply you can edit will appear here, and the ticket joins the queue."}
          </StepDrawer>
        )}
      </section>
    </div>
  );
}
