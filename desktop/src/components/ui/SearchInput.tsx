import { forwardRef, type InputHTMLAttributes } from 'react';
import { Search, X } from 'lucide-react';
import { cn } from '../../utils/cn';

export interface SearchInputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> {
  onClear?: () => void;
  isLoading?: boolean;
}

export const SearchInput = forwardRef<HTMLInputElement, SearchInputProps>(
  (
    {
      className,
      value,
      onChange,
      onClear,
      isLoading,
      placeholder = 'Buscar...',
      disabled,
      ...props
    },
    ref
  ) => {
    const hasValue = Boolean(value && String(value).length > 0);

    const handleClear = () => {
      if (onClear) {
        onClear();
      } else if (onChange) {
        const syntheticEvent = {
          target: { value: '' },
          currentTarget: { value: '' },
        } as React.ChangeEvent<HTMLInputElement>;
        onChange(syntheticEvent);
      }
    };

    return (
      <div className="relative flex w-full items-center">
        {/* Left search icon - pointer-events-none and absolute */}
        <div className="pointer-events-none absolute left-3.5 top-1/2 z-10 -translate-y-1/2 text-gray-700 dark:text-gray-300">
          {isLoading ? (
            <svg className="h-4 w-4 animate-spin text-red-500" viewBox="0 0 24 24">
              <circle
                className="opacity-25"
                cx="12"
                cy="12"
                r="10"
                stroke="currentColor"
                strokeWidth="4"
                fill="none"
              />
              <path
                className="opacity-75"
                fill="currentColor"
                d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
              />
            </svg>
          ) : (
            <Search className="h-4 w-4" />
          )}
        </div>

        {/* Input with strict inline padding-left to guarantee no icon overlap */}
        <input
          ref={ref}
          type="text"
          value={value}
          onChange={onChange}
          disabled={disabled}
          placeholder={placeholder}
          style={{ paddingLeft: '2.5rem', paddingRight: hasValue ? '2.5rem' : '1rem' }}
          className={cn(
            'w-full rounded-lg py-2 text-sm transition-all duration-200',
            'border border-gray-300 bg-white dark:border-white/10 dark:bg-slate-900/70',
            'text-gray-900 placeholder-gray-600 dark:text-gray-100 dark:placeholder-gray-400',
            'shadow-sm backdrop-blur-md',
            'focus:border-red-500/80 focus:outline-none focus:ring-2 focus:ring-red-500/50',
            'disabled:cursor-not-allowed disabled:opacity-50',
            className
          )}
          {...props}
        />

        {/* Right clear button */}
        {hasValue && !disabled && (
          <button
            type="button"
            onClick={handleClear}
            className="absolute right-3 top-1/2 z-10 -translate-y-1/2 rounded-full p-1 text-gray-700 transition-colors hover:bg-black/5 hover:text-gray-900 dark:text-gray-300 dark:hover:bg-white/10 dark:hover:text-white"
            aria-label="Limpiar búsqueda"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        )}
      </div>
    );
  }
);

SearchInput.displayName = 'SearchInput';
