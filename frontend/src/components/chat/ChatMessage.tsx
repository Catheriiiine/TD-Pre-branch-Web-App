import { Landmark, UserRound } from "lucide-react";
import { GuidanceCard } from "@/components/chat/GuidanceCard";
import type { Message } from "@/types/demo";

import { BOOKING_REFERENCE_LENGTH } from "@/lib/demo/appointments";

/** Renders one chat message with any booking reference or guidance. */
export function ChatMessage({ message }: { message: Message }) {
  const assistant = message.role === "assistant";
  return (
    <article
      aria-label={assistant ? "Assistant message" : "Your message"}
      className={`flex gap-3 ${assistant ? "" : "flex-row-reverse"}`}
    >
      <span
        className={`mt-1 flex size-8 shrink-0 items-center justify-center rounded-full ${assistant ? "bg-white text-primary" : "border border-line bg-white text-muted"}`}
      >
        {assistant ? <Landmark size={18} /> : <UserRound size={18} />}
      </span>
      <div className={`min-w-0 max-w-[92%] ${assistant ? "flex-1" : ""}`}>
        <p
          className={`mb-1.5 text-support font-semibold ${assistant ? "text-muted" : "text-right text-muted"}`}
        >
          {assistant ? "Service Assistant" : "You"}
        </p>
        <div
          className={
            assistant
              ? "text-body leading-6 text-ink"
              : "rounded-xl rounded-tr-sm bg-surface px-4 py-3 text-body leading-6 text-ink"
          }
        >
          <p className="whitespace-pre-wrap wrap-anywhere">{message.content}</p>
        </div>
        {message.booking && (
          <p className="mt-3 rounded-sm border border-line bg-highlight px-3 py-2 text-support text-heading">
            Simulation reference:{" "}
            {message.booking.id.slice(0, BOOKING_REFERENCE_LENGTH).toUpperCase()}
          </p>
        )}
        {message.guidance && (
          <GuidanceCard
            guidance={message.guidance}
            isBookingConfirmation={Boolean(message.booking)}
          />
        )}
      </div>
    </article>
  );
}
