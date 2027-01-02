import { Check, Monitor, Landmark, Phone, Banknote } from "lucide-react";
import { channels } from "@/lib/demo/scenarios";
import type { Guidance } from "@/types/demo";

export const channelIcons = {
  online: Monitor,
  atm: Banknote,
  phone: Phone,
  branch: Landmark,
};

/** Shows the sample steps or documents for a task. */
export function GuidanceCard({
  guidance,
  isBookingConfirmation,
}: {
  guidance: Guidance;
  isBookingConfirmation: boolean;
}) {
  const { task, kind } = guidance;
  const branchVisit = isBookingConfirmation && kind === "documents";
  const Icon = branchVisit ? channelIcons.branch : channelIcons[task.channel];
  return (
    <div className="mt-4 overflow-hidden rounded-sm border border-line bg-white">
      <div className="flex items-center gap-3 border-b border-line bg-highlight px-4 py-3">
        <span className="text-primary">
          <Icon size={24} />
        </span>
        <div>
          <p className="text-support font-medium text-muted">
            {branchVisit ? "Simulated branch visit" : "Sample recommended channel"}
          </p>
          <p className="mt-0.5 text-lg font-medium text-heading">
            {branchVisit ? "Branch appointment" : channels[task.channel].label}
          </p>
        </div>
      </div>
      <div className="p-4">
        <h3 className="mb-3 text-support font-semibold text-ink">
          {kind === "documents"
            ? "Your sample preparation checklist"
            : "Your next steps"}
        </h3>
        <ol className="space-y-3">
          {(kind === "documents" ? task.checklist : task.steps).map((step, index) => (
            <li key={step} className="flex gap-3 text-body leading-relaxed text-muted">
              <span className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full bg-surface text-support font-semibold text-link">
                {kind === "documents" ? <Check size={16} /> : index + 1}
              </span>
              <span>{step}</span>
            </li>
          ))}
        </ol>
        <details className="mt-4 border-t border-line pt-3 text-support text-muted">
          <summary className="cursor-pointer rounded py-3 text-link underline underline-offset-2 focus-visible:outline-2 focus-visible:outline-focus">
            Mock source · {task.source}
          </summary>
          <p className="mt-2 leading-5">
            A scripted frontend fixture for this university project. Not retrieved from
            TD or verified as banking policy.
          </p>
        </details>
      </div>
    </div>
  );
}
