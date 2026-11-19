import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import PageError from "@/app/error";
import NotFound from "@/app/not-found";
import { ca } from "@/strings/ca";

afterEach(() => cleanup());

describe("error pages", () => {
  it("the 404 page is Catalan and links back to the map", () => {
    render(<NotFound />);
    expect(screen.getByRole("heading", { name: ca.errors.notFoundTitle })).toBeTruthy();
    expect(screen.getByText(ca.errors.notFound)).toBeTruthy();
    expect(screen.getByRole("link", { name: ca.errors.backToMap }).getAttribute("href")).toBe("/");
  });

  it("the error page is Catalan, retries, and links back to the map", () => {
    const retry = vi.fn();
    render(<PageError error={new Error("boom")} retry={retry} />);
    expect(screen.getByRole("alert").textContent).toBe(ca.errors.page);
    expect(screen.queryByText("boom")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: ca.errors.retry }));
    expect(retry).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("link", { name: ca.errors.backToMap }).getAttribute("href")).toBe("/");
  });
});
