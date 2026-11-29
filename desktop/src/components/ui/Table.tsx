import {
  type TableHTMLAttributes,
  type HTMLAttributes,
  type ThHTMLAttributes,
  type TdHTMLAttributes,
  forwardRef,
} from 'react';
import { cn } from '../../utils/cn';

export interface TableProps extends TableHTMLAttributes<HTMLTableElement> {
  variant?: 'default' | 'striped' | 'bordered';
  size?: 'sm' | 'md' | 'lg';
}

export const Table = forwardRef<HTMLTableElement, TableProps>(
  ({ className, variant = 'default', size = 'md', children, ...props }, ref) => {
    const variants = {
      default: 'divide-y divide-gray-100 dark:divide-white/5',
      striped: 'divide-y divide-gray-100 dark:divide-white/5',
      bordered:
        'border border-gray-200 dark:border-white/10 divide-y divide-gray-100 dark:divide-white/5',
    };

    const sizes = {
      sm: 'text-xs',
      md: 'text-sm',
      lg: 'text-base',
    };

    return (
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white/60 backdrop-blur-md dark:border-white/10 dark:bg-slate-900/50">
        <table
          ref={ref}
          className={cn('w-full text-left', variants[variant], sizes[size], className)}
          {...props}
        >
          {children}
        </table>
      </div>
    );
  }
);

Table.displayName = 'Table';

export const TableHeader = forwardRef<
  HTMLTableSectionElement,
  HTMLAttributes<HTMLTableSectionElement>
>(({ className, ...props }, ref) => (
  <thead
    ref={ref}
    className={cn(
      'border-b border-slate-200 bg-slate-100/80 font-semibold text-gray-700 dark:border-white/10 dark:bg-slate-950/60 dark:text-gray-300',
      className
    )}
    {...props}
  />
));

TableHeader.displayName = 'TableHeader';

export const TableBody = forwardRef<
  HTMLTableSectionElement,
  HTMLAttributes<HTMLTableSectionElement>
>(({ className, ...props }, ref) => (
  <tbody
    ref={ref}
    className={cn('divide-y divide-gray-100 dark:divide-white/5', className)}
    {...props}
  />
));

TableBody.displayName = 'TableBody';

export const TableRow = forwardRef<HTMLTableRowElement, HTMLAttributes<HTMLTableRowElement>>(
  ({ className, ...props }, ref) => (
    <tr
      ref={ref}
      className={cn(
        'transition-colors duration-150 hover:bg-gray-50/80 dark:hover:bg-white/5',
        className
      )}
      {...props}
    />
  )
);

TableRow.displayName = 'TableRow';

export const TableHead = forwardRef<HTMLTableCellElement, ThHTMLAttributes<HTMLTableCellElement>>(
  ({ className, ...props }, ref) => (
    <th
      ref={ref}
      className={cn(
        'px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-600 dark:text-gray-400',
        className
      )}
      {...props}
    />
  )
);

TableHead.displayName = 'TableHead';

export const TableCell = forwardRef<HTMLTableCellElement, TdHTMLAttributes<HTMLTableCellElement>>(
  ({ className, ...props }, ref) => (
    <td
      ref={ref}
      className={cn('px-4 py-3 align-middle text-gray-800 dark:text-gray-200', className)}
      {...props}
    />
  )
);

TableCell.displayName = 'TableCell';
