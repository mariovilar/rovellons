import type { ButtonHTMLAttributes } from "react";
import { cn } from "@/lib/utils";

// The one button of the site. "action" is verdigris, the colour of what can be pressed, for the
// page's primary action; "quiet" is a hairline-framed plate button for everything else. Both keep
// a transparent border so they still read as buttons in forced-colours mode.
type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant: "action" | "quiet";
  size?: "md" | "sm";
};

const base =
  "inline-flex shrink-0 items-center justify-center gap-2 rounded-plate border font-medium whitespace-nowrap " +
  "transition-colors duration-150 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50";

const variants = {
  action:
    "border-transparent bg-verdet text-verdet-ink hover:bg-verdet-hover active:bg-verdet-hover",
  quiet:
    "border-rule-strong bg-plate text-ink hover:border-verdet hover:text-verdet active:border-verdet",
} as const;

const sizes = {
  md: "min-h-11 px-4 text-base",
  sm: "min-h-9 px-3 text-sm",
} as const;

export default function Button({ variant, size = "md", className, type = "button", ...props }: ButtonProps) {
  return <button type={type} className={cn(base, variants[variant], sizes[size], className)} {...props} />;
}
