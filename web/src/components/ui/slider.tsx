"use client"

import * as React from "react"
import { cn } from "cn"
import { Slider as SliderPrimitive } from "radix-ui"

// The folio's slider (shadcn source adapted to the site's world): the track is the folio's dotted
// stage line, a row of sepia dots with no filled range, and the thumb is a filled leaf-green dot
// (the colour of what can be pressed) inside a cream ring and a leaf hairline, the stage line's
// "selected" mark. The root is the touch target: its height comes from the caller (44 px where
// the layout allows). Thumbs take their accessible props (aria-label, aria-valuetext) through
// `thumbProps`; Radix only puts a label on a thumb itself when there are several. Focus: the
// site's 2 px leaf ring 2 px off the dot, over a transparent outline that forced-colours mode
// paints. The thumb is 16 px, so its centre runs from 8 px to the width minus 8 px: anything
// drawn in line with the stage (the season profile) is inset by THUMB_INSET_PX.
export const THUMB_INSET_PX = 8

type ThumbProps = Omit<React.ComponentProps<typeof SliderPrimitive.Thumb>, "className">

function Slider({
  className,
  defaultValue,
  value,
  min = 0,
  max = 100,
  thumbProps,
  ...props
}: React.ComponentProps<typeof SliderPrimitive.Root> & { thumbProps?: ThumbProps }) {
  const _values = React.useMemo(
    () =>
      Array.isArray(value)
        ? value
        : Array.isArray(defaultValue)
          ? defaultValue
          : [min, max],
    [value, defaultValue, min, max]
  )

  return (
    <SliderPrimitive.Root
      data-slot="slider"
      defaultValue={defaultValue}
      value={value}
      min={min}
      max={max}
      className={cn(
        "relative flex w-full touch-none items-center select-none data-[disabled]:opacity-50 data-[orientation=vertical]:h-full data-[orientation=vertical]:min-h-44 data-[orientation=vertical]:w-auto data-[orientation=vertical]:flex-col",
        className
      )}
      {...props}
    >
      <SliderPrimitive.Track
        data-slot="slider-track"
        className={cn(
          "relative grow bg-[radial-gradient(circle,var(--rule-strong)_1.1px,transparent_1.4px)] bg-[length:6px_100%] bg-repeat-x data-[orientation=horizontal]:h-1 data-[orientation=horizontal]:w-full data-[orientation=vertical]:h-full data-[orientation=vertical]:w-1"
        )}
      />
      {Array.from({ length: _values.length }, (_, index) => (
        <SliderPrimitive.Thumb
          data-slot="slider-thumb"
          key={index}
          {...thumbProps}
          className="block size-4 shrink-0 cursor-grab rounded-full border-[3px] border-card bg-primary shadow-[0_0_0_1px_var(--primary)] transition-[box-shadow] focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-card active:cursor-grabbing disabled:pointer-events-none disabled:opacity-50 motion-reduce:transition-none"
        />
      ))}
    </SliderPrimitive.Root>
  )
}

export { Slider }
