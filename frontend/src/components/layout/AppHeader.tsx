"use client";

import type { ReactNode } from "react";
import { ArrowUpRight, Landmark, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "@/components/ui/dialog";

/**
 * Sticky top bar: stays visible while scrolling so "My appointments" is always on screen.
 * @param props Component props.
 * @param props.onReset Starts a new conversation.
 * @param props.appointments The "My appointments" button, shown at the top right.
 * @returns The header.
 */
export function AppHeader({ onReset, appointments }: { onReset: () => void; appointments?: ReactNode }) {
  return <header className="sticky top-0 z-40 border-b border-line bg-white/95 backdrop-blur">
    <div className="mx-auto flex h-16 max-w-[1320px] items-center justify-between gap-3 px-4 sm:h-20 sm:gap-4 sm:px-9">
      <a href="#main" className="flex items-center gap-3 rounded-lg focus-visible:outline-2 focus-visible:outline-primary" aria-label="Prebranch home">
        <span className="flex size-10 items-center justify-center rounded-xl bg-primary text-white"><Landmark size={23} strokeWidth={1.6} /></span>
        <span className="text-[20px] font-bold tracking-[-1px] text-ink sm:text-[23px]">prebranch<span className="text-primary">.</span></span>
        <span className="ml-2 hidden border-l border-line pl-4 text-[11px] leading-4 text-muted lg:block">A little guidance.<br />Before you go.</span>
      </a>
      <nav aria-label="Main navigation" className="flex items-center gap-2 sm:gap-3">
        <Dialog>
          <DialogTrigger asChild><Button variant="ghost" size="sm" className="hidden lg:inline-flex">How it works <ArrowUpRight size={13} /></Button></DialogTrigger>
          <DialogContent>
            <p className="eyebrow mb-3">Made for learning</p>
            <DialogTitle className="text-2xl font-semibold tracking-tight">A preview of a better next step.</DialogTitle>
            <DialogDescription className="mt-3 text-sm leading-6 text-muted">This TD-inspired university project uses scripted examples to show how a pre-branch assistant could work. It is not affiliated with TD.</DialogDescription>
            <ol className="my-6 space-y-4 text-sm leading-6 text-ink">
              <li><strong>1. Choose a task.</strong> Explore a sample banking scenario.</li>
              <li><strong>2. Find a channel.</strong> See online, ATM, phone, or branch guidance.</li>
              <li><strong>3. Plan a visit.</strong> Try a simulated appointment and checklist.</li>
            </ol>
            <div className="rounded-xl bg-surface p-4 text-xs leading-5 text-muted">All guidance, branches, and appointment times are mock data. No banking service is connected. Chat disappears when you refresh; simulated appointments are saved for this browser. Do not enter personal or account information.</div>
          </DialogContent>
        </Dialog>
        <Button onClick={onReset} variant="outline" size="sm" aria-label="New conversation"><Plus size={15} /><span className="hidden sm:inline">New conversation</span></Button>
        {appointments}
      </nav>
    </div>
  </header>;
}
