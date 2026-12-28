import {
  Banknote,
  CalendarDays,
  ChartNoAxesCombined,
  ChevronRight,
  CreditCard,
  Landmark,
  Monitor,
  Phone,
} from "lucide-react";
import { tasks } from "@/lib/demo/scenarios";
import type { TaskId } from "@/types/demo";

const icons = {
  chequing: Landmark,
  debit: CreditCard,
  tfsa: ChartNoAxesCombined,
  cash: Banknote,
  balance: Monitor,
  access: Phone,
  general: CalendarDays,
} satisfies Record<TaskId, typeof Landmark>;

const cardDescriptions = {
  chequing: "Review opening steps and sample ID",
  debit: "See what to bring to the branch",
  tfsa: "Prepare for a TFSA appointment",
  cash: "Review ATM withdrawal steps",
  balance: "Find your balance in online banking",
  access: "Prepare for a phone support call",
  general: "Try a simulated appointment",
} satisfies Record<TaskId, string>;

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
      <div
        className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap"
        aria-label="Example banking tasks"
      >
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
      <h2 id="common-questions" className="mb-2 text-lg font-medium text-heading">
        Common questions
      </h2>
      <ul className="grid gap-3 sm:grid-cols-2">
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
                className="flex h-full min-h-16 w-full items-center gap-3 rounded-sm border border-line bg-white px-3 py-2 text-left hover:border-primary hover:bg-highlight disabled:opacity-50"
              >
                <span className="flex size-9 shrink-0 items-center justify-center text-primary">
                  <Icon size={24} aria-hidden="true" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-body font-semibold text-heading">
                    {title}
                  </span>
                  <span className="mt-0.5 block text-support leading-5 text-muted">
                    {cardDescriptions[task.id]}
                  </span>
                </span>
                <ChevronRight
                  size={18}
                  className="shrink-0 text-primary"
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
