import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";
/** Renders a container with the shared card styles. */
export function Card({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      className={cn("rounded-2xl border border-line bg-white", className)}
      {...props}
    />
  );
}
