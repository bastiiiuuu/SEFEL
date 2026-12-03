import { useId, useRef, type ReactNode } from 'react';
import * as Dialog from '@radix-ui/react-dialog';
import { X } from 'lucide-react';
import { cn } from '../../utils/cn';
import { fluidMotion, useReducedAppMotion } from '../../theme/motion';

export interface ModalProps {
  isOpen: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children: ReactNode;
  size?: 'sm' | 'md' | 'lg' | 'xl' | 'full';
  showCloseButton?: boolean;
  closeOnOverlayClick?: boolean;
  closeOnEscape?: boolean;
}

const sizes = {
  sm: 'max-w-sm',
  md: 'max-w-md',
  lg: 'max-w-lg',
  xl: 'max-w-xl',
  full: 'max-w-4xl',
};

export function Modal({
  isOpen,
  onClose,
  title,
  description,
  children,
  size = 'md',
  showCloseButton = true,
  closeOnOverlayClick = true,
  closeOnEscape = true,
}: ModalProps) {
  const opener = useRef<HTMLElement | null>(null);
  const id = useId();
  const reduced = useReducedAppMotion();
  const duration = reduced ? '0ms' : `${fluidMotion.dialog}s`;

  return (
    <Dialog.Root
      open={isOpen}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay
          style={{ animationDuration: duration }}
          className="cx-form-overlay fixed inset-0 z-50 bg-black/60 backdrop-blur-sm"
        />
        <Dialog.Content
          style={{ animationDuration: duration }}
          aria-describedby={description ? id : undefined}
          className={cn(
            'cx-form-dialog fixed left-1/2 top-1/2 z-50 max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-2xl border border-[var(--cx-line)] bg-[var(--cx-raised)] p-5 text-[var(--cx-ink)] shadow-2xl',
            sizes[size]
          )}
          onOpenAutoFocus={() => {
            opener.current =
              document.activeElement instanceof HTMLElement ? document.activeElement : null;
          }}
          onCloseAutoFocus={(event) => {
            if (opener.current?.isConnected) {
              event.preventDefault();
              opener.current.focus();
            }
          }}
          onPointerDownOutside={(event) => {
            if (!closeOnOverlayClick) event.preventDefault();
          }}
          onEscapeKeyDown={(event) => {
            if (!closeOnEscape) event.preventDefault();
          }}
        >
          <header className="mb-4 flex items-start justify-between gap-4 border-b border-[var(--cx-line)] pb-3">
            <div>
              <Dialog.Title className="text-base font-semibold">{title}</Dialog.Title>
              {description && (
                <Dialog.Description id={id} className="mt-1 text-sm text-[var(--cx-muted)]">
                  {description}
                </Dialog.Description>
              )}
            </div>
            {showCloseButton && (
              <Dialog.Close
                aria-label="Cerrar diálogo"
                className="rounded-md p-1.5 text-[var(--cx-muted)] transition-colors hover:bg-[var(--cx-glow)] hover:text-[var(--cx-ink)]"
              >
                <X size={18} />
              </Dialog.Close>
            )}
          </header>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
