import { forwardRef, type HTMLAttributes } from 'react';
import { cn } from '../../utils/cn';

export interface GlassPanelProps extends HTMLAttributes<HTMLDivElement> {
  density?: 'compact' | 'normal' | 'relaxed';
}

export const GlassPanel = forwardRef<HTMLDivElement, GlassPanelProps>(
  ({ className, density = 'normal', children, ...props }, ref) => {
    const paddings = {
      compact: 'p-3',
      normal: 'p-5',
      relaxed: 'p-7',
    };

    return (
      <div
        ref={ref}
        className={cn(
          'cx-panel rounded-2xl border backdrop-blur-2xl transition-all',
          'border-slate-200/80 bg-white/80 shadow-sm dark:border-white/10 dark:bg-[#191C1F]/70 dark:shadow-2xl dark:shadow-black/30',
          paddings[density],
          className
        )}
        {...props}
      >
        {children}
      </div>
    );
  }
);

GlassPanel.displayName = 'GlassPanel';
