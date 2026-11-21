// jsdom stand-ins for the browser APIs the Radix slider needs (shadcn Slider: the week scrubber
// and the "a prop meu" radius). jsdom has PointerEvent but no ResizeObserver and no pointer
// capture; these do nothing beyond what the slider reads.
class NoopResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}

if (typeof window !== "undefined") {
  if (!("ResizeObserver" in window)) {
    Object.defineProperty(window, "ResizeObserver", { configurable: true, value: NoopResizeObserver });
  }
  const proto = window.Element.prototype as Element & {
    setPointerCapture?: (id: number) => void;
  };
  if (!proto.setPointerCapture) {
    const captured = new WeakMap<Element, Set<number>>();
    Object.assign(proto, {
      setPointerCapture(this: Element, id: number) {
        const set = captured.get(this) ?? new Set<number>();
        set.add(id);
        captured.set(this, set);
      },
      hasPointerCapture(this: Element, id: number) {
        return captured.get(this)?.has(id) ?? false;
      },
      releasePointerCapture(this: Element, id: number) {
        captured.get(this)?.delete(id);
      },
    });
  }
}
