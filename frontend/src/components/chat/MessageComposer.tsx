"use client";

import { useState, type FormEvent, type KeyboardEvent } from "react";
import { ArrowRight, ArrowUp, LockKeyhole, ShieldCheck } from "lucide-react";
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
        welcome ? "" : "shrink-0 border-t border-line bg-white px-5 pt-4 pb-4 sm:px-7"
      }
    >
      <label
        htmlFor="chat-message"
        className={welcome ? "mb-2 block text-sm font-bold text-ink" : "sr-only"}
      >
        {welcome ? "What would you like to do?" : "Your banking question"}
      </label>
      <div
        className={
          welcome
            ? "welcome-input flex flex-col rounded-lg border bg-white p-2"
            : "flex items-end gap-3 rounded-xl border border-line bg-white p-2 pl-4 focus-within:border-primary focus-within:ring-2 focus-within:ring-primary/10"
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
              : "Ask a question, or try an example above…"
          }
          className={
            welcome
              ? "max-h-40 w-full resize-y bg-transparent px-1 py-1 text-base leading-5 text-ink outline-none placeholder:text-muted disabled:opacity-60"
              : "max-h-32 min-h-12 flex-1 resize-y bg-transparent py-2 text-[13px] leading-6 text-ink outline-none placeholder:text-muted disabled:opacity-60"
          }
        />
        <Button
          type="submit"
          size="icon"
          className={
            welcome
              ? "size-11 self-end disabled:bg-[#c5cfc9] disabled:text-ink disabled:opacity-100"
              : "mb-0.5 shrink-0 rounded-lg"
          }
          aria-label="Send message"
          disabled={disabled || !value.trim() || tooLong}
        >
          {welcome ? (
            <ArrowRight size={18} aria-hidden="true" />
          ) : (
            <ArrowUp size={19} aria-hidden="true" />
          )}
        </Button>
      </div>
      {tooLong && (
        <p id="composer-error" role="alert" className="mt-2 text-xs text-red-700">
          Keep your question to {MAX_MESSAGE_LENGTH.toLocaleString("en-CA")} characters
          or fewer.
        </p>
      )}
      {welcome ? (
        <p
          id="composer-note"
          className="mt-3 flex items-start gap-2 text-xs leading-4 text-muted"
        >
          <ShieldCheck size={15} className="shrink-0 text-primary" aria-hidden="true" />
          For your security, don’t include account numbers, passwords, or other
          sensitive information.
        </p>
      ) : (
        <div
          id="composer-note"
          className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[10px] text-muted"
        >
          <span className="flex items-center gap-1.5">
            <LockKeyhole size={11} aria-hidden="true" /> Keep personal and account
            details private.
          </span>
          <span>Scripted demo · Not live banking advice</span>
        </div>
      )}
    </form>
  );
}
