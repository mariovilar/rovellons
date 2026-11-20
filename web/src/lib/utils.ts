// One class-merging helper for the whole site: the `cn` package the shadcn CLI installs (clsx +
// tailwind-merge semantics), re-exported so project code and the generated components under
// src/components/ui share it (the shape of `shadcn migrate cn`).
export { cn } from "cn";
