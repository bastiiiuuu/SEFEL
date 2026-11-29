import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { Button } from './Button';

describe('Button Component', () => {
  it('renders children correctly', () => {
    render(<Button>Click me</Button>);
    expect(screen.getByRole('button', { name: /click me/i })).toBeInTheDocument();
  });

  it('shows loading spinner when loading is true', () => {
    render(<Button loading>Guardar</Button>);
    const button = screen.getByRole('button');
    expect(button).toBeDisabled();
  });

  it('applies danger variant classes', () => {
    render(<Button variant="danger">Eliminar</Button>);
    const button = screen.getByRole('button');
    expect(button.className).toContain('bg-red-600');
  });
});
