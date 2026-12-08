import { Landmark } from "lucide-react";
import { MessageComposer } from "@/components/chat/MessageComposer";
import { SuggestedTasks } from "@/components/chat/SuggestedTasks";

/** Presents the introduction, first question, and existing scripted examples. */
export function WelcomeScreen({
  onSend,
  disabled,
}: {
  onSend: (question: string) => void;
  disabled: boolean;
}) {
  return (
    <main id="main" className="welcome-content" tabIndex={-1}>
      <div className="mb-6">
        <span className="mb-4 flex size-11 items-center justify-center rounded-lg bg-surface text-primary">
          <Landmark size={22} aria-hidden="true" />
        </span>
        <p className="mb-2 text-xs font-bold tracking-widest text-primary uppercase">
          Pre-branch guidance
        </p>
        <h1 className="text-[1.65rem] leading-[1.15] font-bold tracking-tight text-ink sm:text-3xl">
          How can we help with your banking today?
        </h1>
        <p className="mt-3 text-[0.9375rem] leading-[1.5] text-muted">
          Describe what you need. We’ll help you choose the right service channel and
          prepare for your next step.
        </p>
      </div>
      <MessageComposer onSend={onSend} disabled={disabled} welcome />
      <SuggestedTasks onSelect={onSend} disabled={disabled} />
      <footer className="mt-5 border-t border-line pt-4 text-xs leading-5 text-muted">
        Service information and appointments are simulated.
      </footer>
    </main>
  );
}
