import * as React from "react"
import { cn } from "cn"
import { ChevronDownIcon } from "lucide-react"

// The folio's native select (shadcn source adapted to the site's world): the same sepia frame
// with an inner hairline as the outline Button, on the card surface, ink text, a muted chevron.
// A native control on purpose: on a phone the system picker is the easiest way to choose one of
// thirty seasons. Sizes match the buttons: default 44 px, sm 36 px, step as the week buttons. Focus: the site's 2 px leaf
// ring 2 px off the frame, over a transparent outline for forced-colours mode.
function NativeSelect({
  className,
  size = "default",
  ...props
}: Omit<React.ComponentProps<"select">, "size"> & { size?: "sm" | "default" | "step" }) {
  return (
    <div
      className="group/native-select relative w-fit has-[select:disabled]:opacity-50"
      data-slot="native-select-wrapper"
    >
      <select
        data-slot="native-select"
        data-size={size}
        className={cn(
          "h-11 w-full min-w-0 cursor-pointer appearance-none rounded-md border border-input bg-card py-2 pr-9 pl-3 text-[0.9375rem] font-medium text-foreground outline-1 -outline-offset-4 outline-border transition-[color,border-color,box-shadow] hover:border-primary disabled:pointer-events-none disabled:cursor-not-allowed data-[size=sm]:h-9 data-[size=sm]:py-1 data-[size=sm]:text-sm motion-reduce:transition-none",
          "focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background",
          "aria-invalid:border-destructive",
          size === "step" && "min-w-[7.5rem] pr-8 pl-2.5 text-sm float:h-9 side:short:h-9",
          className
        )}
        {...props}
      />
      <ChevronDownIcon
        className="pointer-events-none absolute top-1/2 right-2.5 size-4 -translate-y-1/2 text-muted-foreground select-none"
        aria-hidden="true"
        data-slot="native-select-icon"
      />
    </div>
  )
}

function NativeSelectOption({
  className,
  ...props
}: React.ComponentProps<"option">) {
  return (
    <option
      data-slot="native-select-option"
      className={cn("bg-[Canvas] text-[CanvasText]", className)}
      {...props}
    />
  )
}

function NativeSelectOptGroup({
  className,
  ...props
}: React.ComponentProps<"optgroup">) {
  return (
    <optgroup
      data-slot="native-select-optgroup"
      className={cn("bg-[Canvas] text-[CanvasText]", className)}
      {...props}
    />
  )
}

export { NativeSelect, NativeSelectOptGroup, NativeSelectOption }
