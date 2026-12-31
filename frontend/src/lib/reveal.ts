/** How long the highlight ring stays on the revealed section. */
const HIGHLIGHT_MS = 1600;
/** How many animation frames to wait for the panel to render. */
const MAX_FRAMES = 30;

/**
 * Scroll an element into view once it exists (e.g. after the booking panel opens),
 * move keyboard focus to it, and briefly highlight it so the user sees where they landed.
 * @param id The element's id, e.g. "your-appointments".
 */
export function revealWhenReady(id: string): void {
  let frames = 0;
  /** Try again on the next frame until the element is on the page. */
  const attempt = () => {
    const element = document.getElementById(id);
    if (!element) {
      frames += 1;
      if (frames < MAX_FRAMES) requestAnimationFrame(attempt);
      return;
    }
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    element.scrollIntoView({
      behavior: reduceMotion ? "auto" : "smooth",
      block: "start",
    });
    element.focus({ preventScroll: true });
    element.classList.add("ring-2", "ring-primary", "ring-offset-4");
    window.setTimeout(
      () => element.classList.remove("ring-2", "ring-primary", "ring-offset-4"),
      HIGHLIGHT_MS,
    );
  };
  requestAnimationFrame(attempt);
}
