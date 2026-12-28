"use client";

import { RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";

/** Shows the assistant identity and provides access to help and reset. */
export function AppHeader({ onReset }: { onReset?: () => void }) {
  return (
    <header className="border-b border-line bg-white">
      <div className="mx-auto flex min-h-16 max-w-[1320px] items-center justify-between gap-2 px-3 sm:gap-3 sm:px-9">
        <a href="#main" className="flex min-w-0 items-center gap-2 rounded-sm sm:gap-3">
          <span
            className="flex size-9 shrink-0 items-center justify-center border-2 border-primary bg-primary text-base font-extrabold tracking-tight text-white ring-1 ring-white ring-inset"
            aria-hidden="true"
          >
            TD
          </span>
          <span>
            <span className="block text-base leading-5 font-bold text-ink">
              Service Assistant
            </span>
            <span className="hidden text-xs leading-4 text-muted min-[360px]:block">
              Find the right way to bank
            </span>
          </span>
        </a>
        <nav aria-label="Main navigation" className="flex shrink-0 items-center gap-2">
          <Dialog>
            <DialogTrigger asChild>
              <Button variant="ghost" size="sm" className="hidden sm:inline-flex">
                How it works
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogTitle className="text-xl font-bold">How it works</DialogTitle>
              <DialogDescription className="mt-3 text-sm leading-6 text-muted">
                Choose a sample question to see a suggested service channel and steps to
                prepare. Some examples let you try a simulated appointment.
              </DialogDescription>
              <p className="mt-4 text-sm leading-6 text-muted">
                All guidance, branches, and appointments are simulated. Refreshing
                clears the conversation and booking details. This university prototype
                is not affiliated with TD. Do not enter personal or account information.
              </p>
            </DialogContent>
          </Dialog>
          {onReset && (
            <Button
              onClick={onReset}
              variant="outline"
              size="sm"
              className="h-11 border-primary/40 px-2.5 text-primary sm:px-4"
              aria-label="New conversation"
              title="New conversation"
            >
              <RotateCcw size={16} aria-hidden="true" />
              <span>New conversation</span>
            </Button>
          )}
        </nav>
      </div>
    </header>
  );
}
