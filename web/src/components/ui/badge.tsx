import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "cn"
import { Slot } from "radix-ui"

// shadcn's Badge on the folio: square corners (the folio's hairline radius) and three folio
// variants for the Read pages, defined here once:
// - status: the verdict of a tested hypothesis, a stamp in a double ink frame (an engraved
//   double hairline) and the serif's letter-spaced capitals, the lead mark of its entry;
// - conjecture: the same stamp drawn with a dashed sepia frame and muted ink, the folio's mark
//   for "not tested" (the week scrubber's in-sample weeks use the same dashed mark);
// - label: an unframed letter-spaced label in muted ink (evidence kinds), so it never reads as
//   the status stamp (AR P1-6).
// The capitals are real uppercase at a reduced size with open tracking (globals.css `smallcaps`:
// the Google cut of EB Garamond has no small-caps feature); the DOM text keeps its case.
const badgeVariants = cva(
  "inline-flex w-fit shrink-0 items-center justify-center gap-1 overflow-hidden rounded-xs border border-transparent px-2 py-0.5 text-xs font-medium whitespace-nowrap transition-[color,box-shadow] focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 aria-invalid:border-destructive aria-invalid:ring-destructive/20 dark:aria-invalid:ring-destructive/40 [&>svg]:pointer-events-none [&>svg]:size-3",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground [a&]:hover:bg-primary/90",
        secondary:
          "bg-secondary text-secondary-foreground [a&]:hover:bg-secondary/90",
        destructive:
          "bg-destructive text-white focus-visible:ring-destructive/20 dark:bg-destructive/60 dark:focus-visible:ring-destructive/40 [a&]:hover:bg-destructive/90",
        outline:
          "border-border text-foreground [a&]:hover:bg-accent [a&]:hover:text-accent-foreground",
        ghost: "[a&]:hover:bg-accent [a&]:hover:text-accent-foreground",
        link: "text-primary underline-offset-4 [a&]:hover:underline",
        status:
          "border-[3px] border-double border-foreground px-2.5 py-1 font-display text-[0.875rem] leading-none tracking-[0.12em] text-foreground uppercase",
        conjecture:
          "border-dashed border-rule-strong px-2.5 py-1 font-display text-[0.875rem] leading-none tracking-[0.12em] text-muted-foreground uppercase",
        label:
          "px-0 py-0 font-display text-[0.8125rem] tracking-[0.12em] text-muted-foreground uppercase",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

function Badge({
  className,
  variant = "default",
  asChild = false,
  ...props
}: React.ComponentProps<"span"> &
  VariantProps<typeof badgeVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot.Root : "span"

  return (
    <Comp
      data-slot="badge"
      data-variant={variant}
      className={cn(badgeVariants({ variant }), className)}
      {...props}
    />
  )
}

export { Badge, badgeVariants }
