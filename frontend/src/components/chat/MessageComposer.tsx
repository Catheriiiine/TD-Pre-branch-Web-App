"use client";

import { useState, type FormEvent, type KeyboardEvent } from "react";
import { ArrowUp, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { MAX_MESSAGE_LENGTH } from "@/lib/demo/chat";

/** Sends a question from either the welcome screen or the conversation. */
export function MessageComposer({
  onSend,
  disabled,
  welcome = false,
}: {
  onSend: (message: string) => void;
  disabled: boolean;
  welcome?: boolean;
}) {
  const [value, setValue] = useState("");
  const tooLong = value.trim().length > MAX_MESSAGE_LENGTH;

  /** Sends valid input and clears the field. */
  const submit = () => {
    if (disabled || !value.trim() || tooLong) return;
    onSend(value);
    setValue("");
  };

  /** Submits from the button without navigating away from the app. */
  const submitForm = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    submit();
  };

  /** Sends with Enter while allowing line breaks and composed text. */
  const keyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  };

  return (
    <form
      onSubmit={submitForm}
      className={
        welcome ? "" : "shrink-0 border-t border-line bg-white px-4 py-3 sm:px-6"
      }
    >
      <label
        htmlFor="chat-message"
        className={
          welcome ? "mb-2 block text-body font-semibold text-heading" : "sr-only"
        }
      >
        {welcome ? "What would you like to do?" : "Your banking question"}
      </label>
      <div
        className={
          welcome
            ? "composer-input flex items-end gap-2 rounded-sm border bg-white p-2 sm:gap-3"
            : "composer-input flex items-end gap-2 rounded-sm border bg-white p-1.5 sm:gap-3"
        }
      >
        <textarea
          id="chat-message"
          rows={2}
          value={value}
          onChange={(event) => setValue(event.target.value)}
          onKeyDown={keyDown}
          disabled={disabled}
          aria-describedby={tooLong ? "composer-note composer-error" : "composer-note"}
          aria-invalid={tooLong}
          placeholder={
            welcome
              ? "For example, how do I open a chequing account?"
              : "Ask a follow-up question…"
          }
          className={
            welcome
              ? "composer-textarea min-h-14 px-2 py-2 text-base leading-6"
              : "composer-textarea min-h-11 px-2 py-1 text-base leading-5"
          }
        />
        <Button
          type="submit"
          size="icon"
          className="size-11 shrink-0 disabled:border disabled:border-input-line disabled:bg-surface disabled:text-muted"
          aria-label="Send message"
          disabled={disabled || !value.trim() || tooLong}
        >
          <ArrowUp size={18} aria-hidden="true" />
        </Button>
      </div>
      {tooLong && (
        <p id="composer-error" role="alert" className="mt-2 text-support text-error">
          Keep your question to {MAX_MESSAGE_LENGTH.toLocaleString("en-CA")} characters
          or fewer.
        </p>
      )}
      {welcome ? (
        <p
          id="composer-note"
          className="mt-3 flex items-start gap-2 text-support leading-5 text-muted"
        >
          <ShieldCheck size={18} className="shrink-0 text-primary" aria-hidden="true" />
          For your security, don’t include account numbers, passwords, or other
          sensitive information.
        </p>
      ) : (
        <div
          id="composer-note"
          className="mt-2 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-support text-muted"
        >
          <span className="flex items-center gap-1.5">
            <ShieldCheck className="text-primary" size={18} aria-hidden="true" /> Keep
            personal and account details private.
          </span>
          <span>Scripted demo · Not live banking advice</span>
        </div>
      )}
    </form>
  );
}
