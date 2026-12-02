import { fluidMotion } from '../../theme/motion';
import { useLayoutEffect, useRef, type RefObject } from 'react';
import { animate, motion, useMotionValue, useTransform } from 'motion/react';

export function ElasticIndicator({
  container,
  activeKey,
  reduced,
}: {
  container: RefObject<HTMLElement | null>;
  activeKey: string;
  reduced: boolean;
}) {
  const top = useMotionValue(0);
  const bottom = useMotionValue(0);
  const scaleY = useTransform([top, bottom], ([a, b]) => Math.max(0, Number(b) - Number(a)) / 36);
  const visible = useMotionValue(0);
  const destination = useRef<{ start: number; end: number } | null>(null);
  useLayoutEffect(() => {
    const host = container.current;
    if (!host) return;
    let stop = () => {};
    const measure = () => {
      const target = host.querySelector<HTMLElement>('[aria-current="page"]');
      if (!target) {
        stop();
        visible.set(0);
        destination.current = null;
        return;
      }
      const next = target.offsetTop;
      const end = next + target.offsetHeight;
      const previous = destination.current;
      if (previous?.start === next && previous.end === end && !reduced) return;
      stop();
      destination.current = { start: next, end };
      visible.set(1);
      if (!previous || reduced) {
        top.jump(next);
        bottom.jump(end);
        return;
      }
      const down = next + end > top.get() + bottom.get();
      const front = animate(top, next, {
        duration: down ? fluidMotion.trailing : fluidMotion.leading,
        delay: down ? fluidMotion.trailDelay : 0,
        ease: fluidMotion.ease,
      });
      const back = animate(bottom, end, {
        duration: down ? fluidMotion.leading : fluidMotion.trailing,
        delay: down ? 0 : fluidMotion.trailDelay,
        ease: fluidMotion.ease,
      });
      stop = () => {
        front.stop();
        back.stop();
      };
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(host);
    return () => {
      observer.disconnect();
      stop();
    };
  }, [activeKey, reduced, container, top, bottom, visible]);
  return (
    <motion.div
      aria-hidden="true"
      className="codex-elastic"
      style={{ y: top, scaleY, opacity: visible }}
    />
  );
}
