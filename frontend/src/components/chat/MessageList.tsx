"use client";

import { useLayoutEffect, useRef } from "react";
import { Landmark } from "lucide-react";
import { ChatMessage } from "@/components/chat/ChatMessage";
import type { Message } from "@/types/demo";

const FOLLOW_DISTANCE_PX = 48;

/** Renders the conversation and its pending reply indicator. */
export function MessageList({
  messages,
  pending,
}: {
  messages: Message[];
  pending: boolean;
}) {
  const container = useRef<HTMLDivElement>(null);
  const messageGroup = useRef<HTMLDivElement>(null);
  const followMessages = useRef(true);

  /** Tracks whether the reader is still at the end of the conversation. */
  const trackScroll = () => {
    const log = container.current;
    if (log) {
      followMessages.current =
        log.scrollHeight - log.clientHeight - log.scrollTop <= FOLLOW_DISTANCE_PX;
    }
  };

  useLayoutEffect(() => {
    const log = container.current;
    const latest = messageGroup.current?.lastElementChild;
    if (!log || !latest || !followMessages.current) return;

    const viewport = log.getBoundingClientRect();
    const message = latest.getBoundingClientRect();
    if (message.bottom > viewport.bottom) {
      log.scrollTop += message.top - viewport.top;
    }
  }, [messages]);
  return (
    <div
      ref={container}
      onScroll={trackScroll}
      className="chat-scroll focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-focus min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-6"
      role="log"
      tabIndex={0}
      aria-label="Conversation"
      aria-live="polite"
      aria-relevant="additions"
    >
      <div ref={messageGroup} className="space-y-6">
        {messages.map((message) => (
          <ChatMessage key={message.id} message={message} />
        ))}
      </div>
      {pending && (
        <div
          role="status"
          className="mt-6 flex items-center gap-3 text-support text-muted"
        >
          <span className="flex size-8 items-center justify-center rounded-sm bg-white text-primary">
            <Landmark size={18} />
          </span>
          <span className="flex gap-1" aria-hidden="true">
            <i className="loading-dot" />
            <i className="loading-dot [animation-delay:150ms]" />
            <i className="loading-dot [animation-delay:300ms]" />
          </span>
          <span>Preparing your sample guidance…</span>
        </div>
      )}
    </div>
  );
}
