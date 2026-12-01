import { useSyncExternalStore } from 'react';
import { useThemeStore } from '../stores/themeStore';

const reducedMotionQuery = '(prefers-reduced-motion: reduce)';

function subscribe(onChange: () => void) {
  const query = window.matchMedia(reducedMotionQuery);
  query.addEventListener('change', onChange);
  return () => query.removeEventListener('change', onChange);
}

function prefersReducedMotion() {
  return window.matchMedia(reducedMotionQuery).matches;
}

export function useReducedAppMotion() {
  const systemReduced = useSyncExternalStore(subscribe, prefersReducedMotion, () => false);
  const enabled = useThemeStore((state) => state.animationsEnabled);
  return systemReduced || !enabled;
}

export const fluidMotion = {
  leading: 0.24,
  trailing: 0.34,
  trailDelay: 0.045,
  module: 0.28,
  moduleExit: 0.2,
  rail: 0.32,
  dialog: 0.22,
  micro: 0.14,
  chart: 260,
  ease: [0.22, 1, 0.36, 1] as [number, number, number, number],
};
