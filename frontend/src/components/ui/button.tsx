import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-sm text-base font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-focus disabled:pointer-events-none disabled:bg-surface disabled:text-muted disabled:border-line",
  {
    variants: {
      variant: {
        default: "bg-primary text-white hover:bg-primary-hover",
        outline: "border border-link bg-white text-link hover:bg-highlight",
        ghost: "text-link hover:bg-highlight hover:text-ink",
      },
      size: { default: "h-11 px-4", sm: "min-h-11 px-3 text-sm", icon: "size-11" },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

/** Renders a button with the requested style and size. */
export function Button({
  className,
  variant,
  size,
  type = "button",
  ...props
}: React.ComponentProps<"button"> & VariantProps<typeof buttonVariants>) {
  return (
    <button
      type={type}
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  );
}
