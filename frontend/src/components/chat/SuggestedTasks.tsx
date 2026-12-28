import {
  CalendarDays,
  ChevronRight,
  CreditCard,
  Globe2,
  Landmark,
  Phone,
  Sprout,
  Wallet,
} from "lucide-react";
import { tasks } from "@/lib/demo/scenarios";
import type { TaskId } from "@/types/demo";

const icons = {
  chequing: Landmark,
  debit: CreditCard,
  tfsa: Sprout,
  cash: Wallet,
  balance: Globe2,
  access: Phone,
  general: CalendarDays,
} satisfies Record<TaskId, typeof Landmark>;

/** Displays scripted questions as welcome rows or compact conversation chips. */
export function SuggestedTasks({
  onSelect,
  disabled,
  compact = false,
}: {
  onSelect: (question: string) => void;
  disabled: boolean;
  compact?: boolean;
}) {
  if (compact) {
    return (
      <div className="flex flex-wrap gap-2" aria-label="Example banking tasks">
        {tasks
          .filter((task) => task.id !== "general")
          .map((task) => (
            <button
              key={task.id}
              onClick={() => onSelect(task.question)}
              disabled={disabled}
              className="suggestion-chip"
            >
              {task.title}
            </button>
          ))}
      </div>
    );
  }

  return (
    <section
      aria-labelledby="common-questions"
      className="mt-5 border-t border-line pt-4"
    >
      <h2 id="common-questions" className="mb-2 text-sm font-bold text-muted">
        Common questions
      </h2>
      <ul className="grid gap-2.5 sm:grid-cols-2">
        {tasks.map((task) => {
          const Icon = icons[task.id];
          const title = task.id === "general" ? "Explore an appointment" : task.title;

          return (
            <li key={task.id}>
              <button
                type="button"
                onClick={() => onSelect(task.question)}
                disabled={disabled}
                aria-label={title}
                className="flex h-full min-h-16 w-full items-center gap-3 rounded-lg border border-line bg-white px-3 py-2 text-left hover:border-primary/40 hover:bg-surface disabled:opacity-50"
              >
                <span className="flex size-9 shrink-0 items-center justify-center rounded-md bg-surface text-primary">
                  <Icon size={17} aria-hidden="true" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-bold text-ink">{title}</span>
                  <span className="mt-0.5 block text-xs leading-4 text-muted">
                    {task.description}
                  </span>
                </span>
                <ChevronRight
                  size={15}
                  className="shrink-0 text-ink"
                  aria-hidden="true"
                />
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
