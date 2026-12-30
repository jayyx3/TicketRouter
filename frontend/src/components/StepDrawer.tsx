import { useRef } from "react";

export type StepState = "idle" | "active" | "done";
export interface Step {
  id: string;
  title: string;
  state: StepState;
  note?: string;
}

const stateText: Record<StepState, string> = { idle: "", active: "Working", done: "Done" };

/** Agent steps as glass sheets. The sheet for the running step moves forward. */
export function StepDrawer({ steps, children }: { steps: Step[]; children?: React.ReactNode }) {
  const tilt = useRef<HTMLOListElement>(null);

  const lean = (event: React.PointerEvent) => {
    if (event.pointerType !== "mouse") return;
    const box = event.currentTarget.getBoundingClientRect();
    const x = (event.clientX - box.left) / box.width - 0.5;
    const y = (event.clientY - box.top) / box.height - 0.5;
    tilt.current?.style.setProperty("--ry", `${-17 + x * 9}deg`);
    tilt.current?.style.setProperty("--rx", `${7 - y * 6}deg`);
  };
  const rest = () => {
    tilt.current?.style.removeProperty("--ry");
    tilt.current?.style.removeProperty("--rx");
  };

  return (
    <div className="drawer px-2 pt-6 pb-10 sm:px-8" onPointerMove={lean} onPointerLeave={rest}>
      <ol ref={tilt} className="drawer-tilt" style={{ height: `${(steps.length - 1) * 4.6 + 15}rem` }}>
        {steps.map((step, i) => (
          <li
            key={step.id}
            className="pane px-6 py-5"
            data-state={step.state}
            aria-current={step.state === "active" ? "step" : undefined}
            style={{ "--i": i + 4 - (steps.length - 1), top: `${i * 4.6}rem` } as React.CSSProperties}
          >
            <div className="flex items-baseline justify-between gap-4">
              <span className="text-lg font-semibold">{step.title}</span>
              <span className="flex items-center gap-2 text-sm text-slate">
                {step.state === "active" && <span className="pulse-dot size-2 rounded-full bg-petrol" />}
                {step.note ?? stateText[step.state]}
              </span>
            </div>
            {i === steps.length - 1 && <div className="mt-4 max-w-md text-slate">{children}</div>}
          </li>
        ))}
      </ol>
    </div>
  );
}
