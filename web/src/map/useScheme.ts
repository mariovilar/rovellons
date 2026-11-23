"use client";
import { useTheme } from "next-themes";
import { useMounted } from "@/ui/useMounted";
import type { Scheme } from "./palette";

/** The theme in use (next-themes: the reader's choice, else the system's); "light" until mounted. */
export function useScheme(): Scheme {
  const { resolvedTheme } = useTheme();
  return useMounted() && resolvedTheme === "dark" ? "dark" : "light";
}
