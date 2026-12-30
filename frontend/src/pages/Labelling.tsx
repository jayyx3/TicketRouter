import { useEffect, useState } from "react";
import { Notice, urgencyMeaning } from "../components/ui";
import { explainError, getJson, sendJson } from "../lib/api";
import { useOptions } from "../lib/options";
import type { Ticket, Urgency } from "../lib/types";

type Label = { category: string; urgency: string; team: string };
type Item = Ticket & { product: string };
const blank: Label = { category: "", urgency: "", team: "" };

export default function Labelling({ active }: { active: boolean }) {
  const options = useOptions();
  const [items, setItems] = useState<Item[]>([]);
  const [labels, setLabels] = useState<Record<string, Label>>({});
  const [index, setIndex] = useState(0);
  const [draft, setDraft] = useState<Label>(blank);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const show = (i: number, all = labels, list = items) => {
    setIndex(i);
    setDraft(all[list[i]?.ticket_id] ?? blank);
  };

  useEffect(() => {
    if (!active || items.length) return;
    getJson<{ tickets: Item[]; labels: Record<string, Label> }>("/api/labelling")
      .then((data) => {
        setItems(data.tickets);
        setLabels(data.labels);
        const next = data.tickets.findIndex((t) => !data.labels[t.ticket_id]);
        show(Math.max(next, 0), data.labels, data.tickets);
        setError("");
      })
      .catch((e) => setError(explainError(e)));
  }, [active]);

  const item = items[index];
  const done = items.filter((t) => labels[t.ticket_id]).length;
  const complete = draft.category && draft.urgency && draft.team;

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await sendJson("PUT", `/api/labelling/${item.ticket_id}`, draft);
      const all = { ...labels, [item.ticket_id]: draft };
      setLabels(all);
      const order = [...items.keys()].map((k) => (index + 1 + k) % items.length);
      show(order.find((i) => !all[items[i].ticket_id]) ?? index, all);
    } catch (e) {
      setError(explainError(e));
    } finally {
      setSaving(false);
    }
  };

  const group = (name: keyof Label, title: string, choices: string[], hint?: (c: string) => string) => (
    <fieldset>
      <legend className="font-semibold">{title}</legend>
      <div className="mt-2 flex flex-wrap gap-2">
        {choices.map((c) => (
          <label
            key={c}
            className="btn btn-quiet cursor-pointer px-3.5 py-2 font-medium has-checked:bg-petrol has-checked:text-white has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-petrol"
          >
            <input
              type="radio"
              className="sr-only"
              name={name}
              checked={draft[name] === c}
              onChange={() => setDraft({ ...draft, [name]: c })}
            />
            {c}
            {hint && <span className="ml-2 font-normal">{hint(c)}</span>}
          </label>
        ))}
      </div>
    </fieldset>
  );

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="px-2">
        <h1 className="text-3xl font-bold tracking-tight">Label test tickets</h1>
        <p className="mt-2 max-w-[70ch] leading-relaxed text-slate">
          Read each ticket and choose what you think is right. Your answers are what the AI gets marked against, so
          decide for yourself and don't check what the AI says first.
        </p>
      </div>
      {error && <Notice>{error}</Notice>}
      {item && options && (
        <>
          <div className="px-2">
            <div className="flex justify-between text-sm">
              <span className="text-slate">Ticket {index + 1} of {items.length}</span>
              <span className="font-semibold">{done} labelled</span>
            </div>
            <div className="mt-2 h-2.5 overflow-hidden rounded-full bg-ink/10 shadow-inner">
              <div className="h-full rounded-full bg-petrol transition-[width]" style={{ width: `${(done / items.length) * 100}%` }} />
            </div>
            {done === items.length && (
              <p className="mt-3 font-medium text-good">
                All tickets are labelled. Run the accuracy check described in the README.
              </p>
            )}
          </div>
          <form onSubmit={save} className="glass space-y-7 p-6 sm:p-9">
            <div>
              <h2 className="text-xl font-semibold">{item.subject}</h2>
              <p className="mt-3 leading-relaxed whitespace-pre-line">{item.body}</p>
              <p className="mt-3 text-sm text-slate">Product: {item.product}</p>
            </div>
            {group("category", "What kind of issue is it?", options.categories)}
            {group("urgency", "How urgent is it?", options.urgencies, (u) => urgencyMeaning[u as Urgency])}
            {group("team", "Who should handle it?", options.teams)}
            <div className="flex flex-wrap gap-3">
              <button className="btn btn-main" disabled={!complete || saving}>Save and go to next</button>
              <button type="button" className="btn btn-quiet" disabled={index === 0} onClick={() => show(index - 1)}>Previous</button>
              <button type="button" className="btn btn-quiet" disabled={index === items.length - 1} onClick={() => show(index + 1)}>Skip</button>
            </div>
          </form>
        </>
      )}
    </div>
  );
}
