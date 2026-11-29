import { fluidMotion } from '../../theme/motion';
import { useLayoutEffect, useRef, type RefObject } from 'react';
import { animate, motion, useMotionValue, useTransform } from 'motion/react';

export function ElasticIndicator({
  container,
  activeKey,
  compact,
  reduced,
}: {
  container: RefObject<HTMLElement | null>;
  activeKey: string;
  compact: boolean;
  reduced: boolean;
}) {
  const top = useMotionValue(0);
  const bottom = useMotionValue(0);
  const height = useTransform([top, bottom], ([a, b]) => Math.max(0, Number(b) - Number(a)));
  const ready = useRef(false);
  useLayoutEffect(() => {
    const host = container.current;
    if (!host) return;
    let stop = () => {};
    const measure = () => {
      const target = host.querySelector<HTMLElement>('[aria-current="page"]');
      if (!target) return;
      stop();
      const next = target.offsetTop;
      const end = next + target.offsetHeight;
      if (!ready.current || reduced) {
        top.set(next);
        bottom.set(end);
        ready.current = true;
        return;
      }
      const down = next > top.get();
      const front = animate(top, next, {
        duration: down ? fluidMotion.trailing : fluidMotion.leading,
        ease: fluidMotion.ease,
      });
      const back = animate(bottom, end, {
        duration: down ? fluidMotion.leading : fluidMotion.trailing,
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
  }, [activeKey, compact, reduced, container, top, bottom]);
  return <motion.div aria-hidden="true" className="codex-elastic" style={{ top, height }} />;
}
