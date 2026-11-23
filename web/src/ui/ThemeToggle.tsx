"use client";
import { MoonIcon, SunIcon } from "lucide-react";
import { useTheme } from "next-themes";
import { Button } from "@/components/ui/button";
import { ca } from "@/strings/ca";
import { useMounted } from "./useMounted";

/**
 * The header's light/dark toggle. Like the docs' toggle, it shows the scheme it switches to
 * (moon in light, sun in dark) and its label names that action. The icon follows data-theme in
 * CSS, so it is right before hydration; the label needs the theme, unknown until mounted (the
 * static HTML says "to dark", the no-JS light page's action). Hidden without JavaScript
 * (SiteNav's noscript style), as Material hides its toggle.
 */
export default function ThemeToggle({ className }: { className?: string }) {
  const { resolvedTheme, setTheme } = useTheme();
  const dark = useMounted() && resolvedTheme === "dark";
  return (
    <Button
      type="button"
      variant="ghost"
      size="icon"
      data-theme-toggle=""
      aria-label={dark ? ca.theme.toLight : ca.theme.toDark}
      onClick={() => setTheme(dark ? "light" : "dark")}
      className={className}
    >
      <MoonIcon className="dark:hidden" />
      <SunIcon className="hidden dark:block" />
    </Button>
  );
}
