import { useEffect, useState } from "react";
import { AccessibilityInfo, Platform } from "react-native";

const REDUCE_QUERY = "(prefers-reduced-motion: reduce)";
let webCssInjected = false;

/**
 * Inject global web CSS once for:
 * - Accessible :focus-visible outlines across keyboard navigation
 * - Tiered prefers-reduced-motion safeguards (removing vestibular triggers, preserving fades/spinners)
 * - Fast touch-action tap responsiveness without blocking pinch-zoom
 */
export function injectWebA11yAndMotionCss() {
  if (webCssInjected || Platform.OS !== "web" || typeof document === "undefined") {
    return;
  }
  webCssInjected = true;
  const style = document.createElement("style");
  style.id = "examate-a11y-motion-css";
  style.textContent = `
    :focus-visible {
      outline: 2px solid #2563eb !important;
      outline-offset: 2px !important;
    }
    button, [role="button"], a {
      touch-action: manipulation;
      -webkit-tap-highlight-color: transparent;
      cursor: pointer;
    }
    @media (prefers-reduced-motion: reduce) {
      *, *::before, *::after {
        animation-duration: 0.01ms !important;
        animation-iteration-count: 1 !important;
        transition-duration: 0.01ms !important;
        scroll-behavior: auto !important;
      }
    }
  `;
  document.head.appendChild(style);
}

/**
 * Cross-platform reduced-motion preference hook honoring OS Accessibility settings on native
 * and prefers-reduced-motion on Web.
 */
export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState<boolean>(() => {
    if (
      Platform.OS === "web" &&
      typeof window !== "undefined" &&
      typeof window.matchMedia === "function"
    ) {
      return window.matchMedia(REDUCE_QUERY).matches;
    }
    return false;
  });

  useEffect(() => {
    if (
      Platform.OS === "web" &&
      typeof window !== "undefined" &&
      typeof window.matchMedia === "function"
    ) {
      const mq = window.matchMedia(REDUCE_QUERY);
      setReduced(mq.matches);
      const listener = (e: MediaQueryListEvent) => setReduced(e.matches);
      mq.addEventListener?.("change", listener);
      return () => mq.removeEventListener?.("change", listener);
    }

    let mounted = true;
    AccessibilityInfo?.isReduceMotionEnabled?.()
      .then((val) => {
        if (mounted) setReduced(Boolean(val));
      })
      .catch(() => {});

    const sub = AccessibilityInfo?.addEventListener?.("reduceMotionChanged", (val) => {
      setReduced(Boolean(val));
    });

    return () => {
      mounted = false;
      sub?.remove?.();
    };
  }, []);

  return reduced;
}
