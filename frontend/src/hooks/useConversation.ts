"use client";

import { useCallback, useReducer, useRef } from "react";
import { conversationReducer, initialConversation } from "@/lib/conversationReducer";
import { getMockReply } from "@/lib/demo/chat";
import { getTask } from "@/lib/demo/scenarios";
import { formatBookingDate } from "@/lib/dates";
import type { DemoBooking } from "@/types/demo";

export function useConversation() {
  const [state, dispatch] = useReducer(conversationReducer, initialConversation);
  const generation = useRef(0);
  const busy = useRef(false);
  const lastText = useRef("");

  const send = useCallback(async (text: string, retry = false) => {
    const content = text.trim();
    if (!content || content.length > 2000 || busy.current) return;
    busy.current = true;
    lastText.current = content;
    const currentGeneration = generation.current;
    if (retry) dispatch({ type: "retry" });
    else dispatch({ type: "send", message: { id: crypto.randomUUID(), role: "user", content } });
    try {
      const reply = await getMockReply(content, state.activeTask, state.booking);
      if (currentGeneration !== generation.current) return;
      dispatch({ type: "reply", reply, message: { id: crypto.randomUUID(), role: "assistant", content: reply.content, guidance: reply.guidance } });
      return reply;
    } catch {
      if (currentGeneration === generation.current) dispatch({ type: "error", message: "The demo could not display a response. Please try again." });
    } finally {
      if (currentGeneration === generation.current) busy.current = false;
    }
  }, [state.activeTask, state.booking]);

  const reset = () => { generation.current += 1; busy.current = false; lastText.current = ""; dispatch({ type: "reset" }); };
  const confirmBooking = (booking: DemoBooking) => {
    const task = getTask(booking.purpose);
    dispatch({ type: "booking", event: { id: crypto.randomUUID(), type: "appointment.confirmed", booking, isMock: true }, message: {
      id: crypto.randomUUID(), role: "assistant", booking,
      content: `You're all set for the demo. Your simulated appointment at ${booking.branch.name} is on ${formatBookingDate(booking.date)} at ${booking.time} (Toronto time).${booking.note ? ` Topic: ${booking.note}.` : ""} No real appointment has been made. Here's your sample preparation checklist.`,
      guidance: { task, kind: "documents" },
    } });
  };

  /**
   * Tell the chat a booking was cancelled.
   * @param booking The cancelled booking.
   * @param next The booking "Where is my appointment?" should talk about now, if any.
   */
  const cancelBooking = (booking: DemoBooking, next: DemoBooking | null) => {
    dispatch({ type: "cancel", next, event: { id: crypto.randomUUID(), type: "appointment.cancelled", booking, isMock: true }, message: {
      id: crypto.randomUUID(), role: "assistant",
      content: `Your simulated appointment at ${booking.branch.name} on ${formatBookingDate(booking.date)} at ${booking.time} is cancelled. That time is open again. No real appointment was affected.`,
    } });
  };

  /**
   * Tell the chat a booking moved to a new time.
   * @param booking The booking after the change.
   * @param previous The booking before the change.
   */
  const changeBooking = (booking: DemoBooking, previous: DemoBooking) => {
    dispatch({ type: "reschedule", event: { id: crypto.randomUUID(), type: "appointment.rescheduled", booking, isMock: true }, message: {
      id: crypto.randomUUID(), role: "assistant", booking,
      content: `Your simulated appointment is changed to ${booking.branch.name} on ${formatBookingDate(booking.date)} at ${booking.time} (Toronto time). Your old time, ${formatBookingDate(previous.date)} at ${previous.time}, is open again. No real appointment was affected.`,
    } });
  };

  return { ...state, send, reset, confirmBooking, cancelBooking, changeBooking, retry: () => send(lastText.current, true), setPanelOpen: (open: boolean) => dispatch({ type: "panel", open }) };
}
