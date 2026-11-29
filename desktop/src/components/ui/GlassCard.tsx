import { forwardRef, type HTMLAttributes, type ReactNode } from 'react';
import { cn } from '../../utils/cn';

export interface GlassCardProps extends HTMLAttributes<HTMLDivElement> {
  glow?: boolean;
  interactive?: boolean;
}

export const GlassCard = forwardRef<HTMLDivElement, GlassCardProps>(
  ({ className, glow = false, interactive = false, children, ...props }, ref) => {
    return (
      <div
        ref={ref}
        className={cn(
          'cx-panel relative overflow-hidden rounded-xl border transition-all duration-200',
          'bg-white/80 backdrop-blur-xl dark:bg-[#191C1F]/75',
          'border-slate-200/80 shadow-sm dark:border-white/10 dark:shadow-xl dark:shadow-black/25',
          interactive &&
            'cursor-pointer hover:border-slate-300 hover:bg-white/95 dark:hover:border-white/20 dark:hover:bg-[#191C1F]/90',
          glow && 'shadow-red-950/20 ring-1 ring-red-500/30',
          className
        )}
        {...props}
      >
        {children}
      </div>
    );
  }
);

GlassCard.displayName = 'GlassCard';

export interface GlassCardHeaderProps extends Omit<HTMLAttributes<HTMLDivElement>, 'title'> {
  title?: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
}

export const GlassCardHeader = forwardRef<HTMLDivElement, GlassCardHeaderProps>(
  ({ className, title, subtitle, actions, children, ...props }, ref) => {
    return (
      <div
        ref={ref}
        className={cn(
          'dark:border-white/8 flex items-center justify-between gap-4 border-b border-slate-200/80 px-5 py-4',
          className
        )}
        {...props}
      >
        {(title || subtitle) && (
          <div>
            {title && (
              <h3 className="flex items-center gap-2 text-base font-semibold text-gray-900 dark:text-gray-100">
                {title}
              </h3>
            )}
            {subtitle && (
              <p className="mt-0.5 text-xs text-gray-500 dark:text-gray-400">{subtitle}</p>
            )}
          </div>
        )}
        {children}
        {actions && <div className="flex items-center gap-2">{actions}</div>}
      </div>
    );
  }
);

GlassCardHeader.displayName = 'GlassCardHeader';

export const GlassCardContent = forwardRef<HTMLDivElement, HTMLAttributes<HTMLDivElement>>(
  ({ className, children, ...props }, ref) => {
    return (
      <div ref={ref} className={cn('p-5', className)} {...props}>
        {children}
      </div>
    );
  }
);

GlassCardContent.displayName = 'GlassCardContent';
