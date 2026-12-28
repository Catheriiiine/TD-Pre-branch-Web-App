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
      <div className="mb-4">
        <p className="mb-2 text-body font-semibold text-heading">Pre-branch guidance</p>
        <h1 className="text-[26px] leading-[34px] font-medium text-heading">
          How can we help with your banking today?
        </h1>
        <p className="mt-2 text-body text-muted">
          Describe what you need. We’ll help you choose the right service channel and
          prepare for your next step.
        </p>
      </div>
      <MessageComposer onSend={onSend} disabled={disabled} welcome />
      <SuggestedTasks onSelect={onSend} disabled={disabled} />
      <footer className="mt-5 border-t border-line pt-4 text-support leading-5 text-muted">
        Service information and appointments are simulated.
      </footer>
    </main>
  );
}
