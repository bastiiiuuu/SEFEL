import { forwardRef } from 'react';
import * as SelectPrimitive from '@radix-ui/react-select';
import { Check, ChevronDown, ChevronUp } from 'lucide-react';
import { cn } from '../../utils/cn';

export interface GlassSelectOption {
  value: string;
  label: string;
  description?: string;
  disabled?: boolean;
}

export interface GlassSelectProps {
  value?: string;
  defaultValue?: string;
  onValueChange?: (value: string) => void;
  options: GlassSelectOption[];
  placeholder?: string;
  label?: string;
  error?: string;
  disabled?: boolean;
  className?: string;
  triggerClassName?: string;
}

export const GlassSelect = forwardRef<HTMLButtonElement, GlassSelectProps>(
  (
    {
      value,
      defaultValue,
      onValueChange,
      options,
      placeholder = 'Seleccionar...',
      label,
      error,
      disabled,
      className,
      triggerClassName,
    },
    ref
  ) => {
    return (
      <div className={cn('flex w-full flex-col gap-1.5', className)}>
        {label && (
          <label className="text-xs font-semibold uppercase tracking-wider text-gray-700 dark:text-gray-300">
            {label}
          </label>
        )}
        <SelectPrimitive.Root
          value={value}
          defaultValue={defaultValue}
          onValueChange={onValueChange}
          disabled={disabled}
        >
          <SelectPrimitive.Trigger
            ref={ref}
            className={cn(
              'flex w-full items-center justify-between rounded-lg border px-3 py-2 text-sm transition-all duration-150',
              'border-gray-300 bg-white dark:border-white/10 dark:bg-slate-900/80',
              'text-gray-900 placeholder-gray-400 dark:text-gray-100 dark:placeholder-gray-400',
              'focus:border-red-500/80 focus:outline-none focus:ring-2 focus:ring-red-500/50',
              'disabled:cursor-not-allowed disabled:opacity-50',
              'shadow-sm backdrop-blur-md',
              error && 'border-red-500 focus:ring-red-500',
              triggerClassName
            )}
          >
            <SelectPrimitive.Value placeholder={placeholder} />
            <SelectPrimitive.Icon asChild>
              <ChevronDown className="ml-2 h-4 w-4 text-gray-700 dark:text-gray-300" />
            </SelectPrimitive.Icon>
          </SelectPrimitive.Trigger>

          <SelectPrimitive.Portal>
            <SelectPrimitive.Content
              position="popper"
              sideOffset={4}
              className={cn(
                'animate-in fade-in-80 z-50 max-h-80 min-w-[8rem] overflow-hidden rounded-xl border p-1 shadow-2xl',
                'dark:border-white/12 border-gray-200 bg-white/95 dark:bg-slate-950/95',
                'text-gray-900 backdrop-blur-xl dark:text-gray-100'
              )}
            >
              <SelectPrimitive.ScrollUpButton className="flex h-6 items-center justify-center bg-transparent text-gray-700 dark:text-gray-300">
                <ChevronUp className="h-4 w-4" />
              </SelectPrimitive.ScrollUpButton>

              <SelectPrimitive.Viewport className="p-1">
                {options.map((opt) => (
                  <SelectPrimitive.Item
                    key={opt.value}
                    value={opt.value}
                    disabled={opt.disabled}
                    className={cn(
                      'relative flex cursor-pointer select-none items-center justify-between rounded-md px-3 py-2 text-sm outline-none transition-colors',
                      'text-gray-800 dark:text-gray-200',
                      'focus:bg-red-600/15 focus:text-red-800 dark:focus:text-red-300',
                      'data-[highlighted]:bg-red-600/15 data-[highlighted]:text-red-800 dark:data-[highlighted]:text-red-300',
                      'data-[disabled]:pointer-events-none data-[disabled]:opacity-40'
                    )}
                  >
                    <div className="flex flex-col">
                      <SelectPrimitive.ItemText>{opt.label}</SelectPrimitive.ItemText>
                      {opt.description && (
                        <span className="text-xs text-gray-700 dark:text-gray-300">
                          {opt.description}
                        </span>
                      )}
                    </div>
                    <SelectPrimitive.ItemIndicator className="ml-2">
                      <Check className="h-4 w-4 text-red-600 dark:text-red-400" />
                    </SelectPrimitive.ItemIndicator>
                  </SelectPrimitive.Item>
                ))}
              </SelectPrimitive.Viewport>

              <SelectPrimitive.ScrollDownButton className="flex h-6 items-center justify-center bg-transparent text-gray-700 dark:text-gray-300">
                <ChevronDown className="h-4 w-4" />
              </SelectPrimitive.ScrollDownButton>
            </SelectPrimitive.Content>
          </SelectPrimitive.Portal>
        </SelectPrimitive.Root>
        {error && <p className="mt-0.5 text-xs text-red-500">{error}</p>}
      </div>
    );
  }
);

GlassSelect.displayName = 'GlassSelect';
