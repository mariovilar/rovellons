import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "cn"
import { Slot } from "radix-ui"

// The folio's buttons, defined once here (shadcn source adapted to the site's world):
// - default: filled leaf green (the only colour of what can be pressed) with an engraved inset
//   hairline in the primary-foreground (cream) colour, drawn as an inset outline;
// - outline: a sepia frame with an inner hairline, ink text, leaf on hover;
// - ghost / link / secondary / destructive as shipped, on the folio tokens.
// Focus: a 2 px leaf ring 2 px off the button, the site's focus mark (globals.css), over a
// transparent outline (outline-hidden) that forced-colours mode paints when it drops the ring.
// Sizes are touch-first: default 44 px, sm 36 px, icon 44 px. Every variant keeps a border (at
// least transparent) so the button still reads as one in forced-colours mode.
const buttonVariants = cva(
  "inline-flex shrink-0 items-center justify-center gap-2 rounded-md border border-transparent text-[0.9375rem] font-medium whitespace-nowrap transition-[color,background-color,border-color,box-shadow] focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:pointer-events-none disabled:opacity-50 aria-invalid:border-destructive aria-invalid:ring-destructive/20 motion-reduce:transition-none [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-5",
  {
    variants: {
      variant: {
        default:
          "bg-primary text-primary-foreground outline-1 -outline-offset-4 outline-primary-foreground/70 hover:bg-primary/90",
        destructive:
          "bg-destructive text-primary-foreground hover:bg-destructive/90 focus-visible:ring-destructive/20",
        outline:
          "border-input bg-card text-foreground outline-1 -outline-offset-4 outline-border hover:border-primary hover:text-primary",
        secondary:
          "bg-secondary text-secondary-foreground hover:bg-secondary/80",
        ghost:
          "text-foreground hover:bg-accent hover:text-accent-foreground",
        link: "text-primary underline-offset-4 hover:underline",
      },
      size: {
        default: "h-11 px-5 has-[>svg]:px-4",
        xs: "h-7 gap-1 px-2 text-xs has-[>svg]:px-1.5 [&_svg:not([class*='size-'])]:size-3.5",
        sm: "h-9 gap-1.5 px-3.5 text-sm has-[>svg]:px-3",
        lg: "h-12 px-6 text-base has-[>svg]:px-5",
        icon: "size-11",
        "icon-xs": "size-7 [&_svg:not([class*='size-'])]:size-3.5",
        "icon-sm": "size-9",
        "icon-lg": "size-12 [&_svg:not([class*='size-'])]:size-6",
        // The map page's sizes, set by its layouts (globals.css float/side/short/low variants):
        // - step: the week buttons, 44 px (36 px floating with a mouse, and in the low side
        //   column), arrow only in the side column and on phones under 375 px (their word is
        //   hidden by the caller, the accessible name stays);
        // - overlay: the buttons over the map ("a prop meu"), 44 px, compact (36 px, 13 px text,
        //   no icon) on short screens and phones under 375 px so both fit one row;
        // - icon-overlay: a close button on those slips (36 px when short, floating with a mouse,
        //   and on phones under 375 px).
        step: "h-11 gap-1.5 px-2.5 text-sm has-[>svg]:px-2.5 float:h-9 side:size-11 side:px-0 side:has-[>svg]:px-0 side:short:size-9 max-[23.4rem]:size-11 max-[23.4rem]:px-0 max-[23.4rem]:has-[>svg]:px-0",
        overlay:
          "h-11 px-5 has-[>svg]:px-4 short:h-9 short:gap-1 short:px-2 short:text-[0.8125rem] short:has-[>svg]:px-2 short:[&_svg]:hidden max-[23.4rem]:h-9 max-[23.4rem]:px-3 max-[23.4rem]:text-sm max-[23.4rem]:has-[>svg]:px-3 max-[23.4rem]:[&_svg]:hidden",
        "icon-overlay": "size-11 short:size-9 float:size-9 max-[23.4rem]:size-9",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
)

function Button({
  className,
  variant = "default",
  size = "default",
  asChild = false,
  ...props
}: React.ComponentProps<"button"> &
  VariantProps<typeof buttonVariants> & {
    asChild?: boolean
  }) {
  const Comp = asChild ? Slot.Root : "button"

  return (
    <Comp
      data-slot="button"
      data-variant={variant}
      data-size={size}
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  )
}

export { Button, buttonVariants }
