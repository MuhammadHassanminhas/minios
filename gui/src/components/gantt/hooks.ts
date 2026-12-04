import { useSyncExternalStore } from "react";

const MOTION = "(prefers-reduced-motion: reduce)";

function watchMotion(notify: () => void) {
  const query = matchMedia(MOTION);
  query.addEventListener("change", notify);
  return () => query.removeEventListener("change", notify);
}

export function useReducedMotion() {
  return useSyncExternalStore(
    watchMotion,
    () => matchMedia(MOTION).matches,
    () => false,
  );
}

function watchTheme(notify: () => void) {
  const observer = new MutationObserver(notify);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  return () => observer.disconnect();
}

export function useThemeName() {
  return useSyncExternalStore(
    watchTheme,
    () => document.documentElement.dataset.theme ?? "light",
    () => "light",
  );
}
