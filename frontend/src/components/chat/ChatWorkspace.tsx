"use client";

import { useState } from "react";
import {
  ArrowRight,
  CalendarDays,
  CircleHelp,
  Landmark,
  RotateCcw,
} from "lucide-react";
import { AppHeader } from "@/components/layout/AppHeader";
import { PrototypeNotice } from "@/components/layout/PrototypeNotice";
import { SuggestedTasks } from "@/components/chat/SuggestedTasks";
import { WelcomeScreen } from "@/components/chat/WelcomeScreen";
import { MessageList } from "@/components/chat/MessageList";
import { MessageComposer } from "@/components/chat/MessageComposer";
import { AppointmentPanel } from "@/components/appointments/AppointmentPanel";
import { Button } from "@/components/ui/button";
import { useConversation } from "@/hooks/useConversation";
import { useAppointmentBooking } from "@/hooks/useAppointmentBooking";
import { followUpQuestions } from "@/lib/demo/scenarios";

/** Keeps one conversation and its booking state across the welcome and chat views. */
export function ChatWorkspace() {
  const conversation = useConversation();
  const booking = useAppointmentBooking(conversation.confirmBooking);
  const [version, setVersion] = useState(0);
  const [showExamples, setShowExamples] = useState(false);
  const busy = conversation.pending || booking.pending;
  /** Sends a question and prefills the booking purpose when requested. */
  const send = async (text: string) => {
    if (busy) return;
    setShowExamples(false);
    const reply = await conversation.send(text);
    if (reply?.openBooking && reply.taskId) booking.prefill(reply.taskId);
  };
  /** Clears the conversation, booking, and composer state. */
  const reset = () => {
    conversation.reset();
    booking.reset();
    setVersion((value) => value + 1);
    setShowExamples(false);
    requestAnimationFrame(() => document.getElementById("chat-message")?.focus());
  };
  /** Closes the appointment panel and returns focus to the composer. */
  const closePanel = () => {
    conversation.setPanelOpen(false);
    requestAnimationFrame(() => document.getElementById("chat-message")?.focus());
  };
  /** Opens the current booking or sends the existing booking prompt. */
  const book = () => {
    if (booking.confirmation) conversation.setPanelOpen(true);
    else void send(followUpQuestions.booking);
  };

  const active = conversation.messages.length > 0;

  return (
    <div className={active ? "service-shell service-shell-active" : "service-shell"}>
      <PrototypeNotice />
      <AppHeader onReset={active ? reset : undefined} />
      {!active ? (
        <WelcomeScreen key={version} onSend={send} disabled={busy} />
      ) : (
        <main
          id="main"
          tabIndex={-1}
          className={`conversation-workspace ${conversation.panelOpen ? "conversation-workspace-booking" : ""}`}
        >
          <section
            aria-label="Banking assistant"
            className="flex min-h-0 min-w-0 flex-col overflow-hidden rounded-xl border border-line bg-white"
          >
            <div className="flex shrink-0 items-center gap-3 border-b border-line px-4 py-3 sm:px-6">
              <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-surface text-primary">
                <Landmark size={19} aria-hidden="true" />
              </span>
              <h1 className="text-base font-bold text-ink">Your conversation</h1>
            </div>
            <MessageList
              messages={conversation.messages}
              pending={conversation.pending}
            />
            {conversation.error && (
              <div
                role="alert"
                className="mx-5 mb-3 flex items-center justify-between gap-3 rounded-lg bg-red-50 p-3 text-xs text-red-800"
              >
                <p>{conversation.error}</p>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => void conversation.retry()}
                  disabled={busy}
                >
                  <RotateCcw size={12} />
                  Retry
                </Button>
              </div>
            )}
            <div className="shrink-0 border-t border-line/70 px-5 py-3 sm:px-7">
              <div className="flex flex-wrap gap-2">
                {conversation.activeTask && (
                  <button
                    className="suggestion-chip"
                    disabled={busy}
                    onClick={() => void send(followUpQuestions.documents)}
                  >
                    What should I bring?
                  </button>
                )}
                {conversation.activeTask && (
                  <button
                    className="suggestion-chip"
                    disabled={busy}
                    onClick={() => void send(followUpQuestions.steps)}
                  >
                    Next steps <ArrowRight size={11} />
                  </button>
                )}
                {conversation.booking && (
                  <button
                    className="suggestion-chip"
                    disabled={busy}
                    onClick={() => void send(followUpQuestions.location)}
                  >
                    Where is my appointment?
                  </button>
                )}
                <button
                  className="suggestion-chip"
                  disabled={busy}
                  aria-expanded={showExamples}
                  onClick={() => setShowExamples((value) => !value)}
                >
                  <CircleHelp size={12} />
                  Explore another task
                </button>
                {!conversation.panelOpen && (
                  <button className="suggestion-chip" onClick={book} disabled={busy}>
                    <CalendarDays size={14} aria-hidden="true" />
                    {booking.confirmation
                      ? "View simulated booking"
                      : "Explore an appointment"}
                  </button>
                )}
              </div>
              {showExamples && (
                <div className="mt-3 border-t border-line pt-3">
                  <SuggestedTasks compact onSelect={send} disabled={busy} />
                </div>
              )}
            </div>
            <MessageComposer key={version} onSend={send} disabled={busy} />
          </section>
          {conversation.panelOpen && (
            <AppointmentPanel
              open
              onClose={closePanel}
              booking={booking}
              disabled={conversation.pending}
            />
          )}
        </main>
      )}
    </div>
  );
}
