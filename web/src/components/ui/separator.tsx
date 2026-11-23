"use client"

import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "cn"
import { Separator as SeparatorPrimitive } from "radix-ui"

// shadcn's Separator with the folio's rules, defined here once:
// - default: the sepia hairline (--border);
// - strong: the darker sepia rule (--rule-strong), for the head of a chapter;
// - dashed: a dashed sepia rule, the folio's mark for "not tested" (conjectures on /troballes,
//   like the dashed mark of the in-sample weeks on the map).
const separatorVariants = cva(
  "shrink-0 data-[orientation=horizontal]:w-full data-[orientation=vertical]:h-full",
  {
    variants: {
      variant: {
        default:
          "bg-border data-[orientation=horizontal]:h-px data-[orientation=vertical]:w-px",
        strong:
          "bg-rule-strong data-[orientation=horizontal]:h-px data-[orientation=vertical]:w-px",
        dashed:
          "border-dashed border-rule-strong data-[orientation=horizontal]:h-0 data-[orientation=horizontal]:border-t data-[orientation=vertical]:w-0 data-[orientation=vertical]:border-l",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

function Separator({
  className,
  orientation = "horizontal",
  decorative = true,
  variant = "default",
  ...props
}: React.ComponentProps<typeof SeparatorPrimitive.Root> &
  VariantProps<typeof separatorVariants>) {
  return (
    <SeparatorPrimitive.Root
      data-slot="separator"
      data-variant={variant}
      decorative={decorative}
      orientation={orientation}
      className={cn(separatorVariants({ variant }), className)}
      {...props}
    />
  )
}

export { Separator, separatorVariants }
