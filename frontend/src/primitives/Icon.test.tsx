import { describe, it, expect } from 'vitest';
import { render } from '@testing-library/react';
import { Icon } from './Icon';

describe('Icon', () => {
  it('renders a registered glyph with default size 14', () => {
    const { container } = render(<Icon name="arrow-left" />);
    const svg = container.querySelector('svg')!;
    expect(svg).toBeInTheDocument();
    expect(svg.getAttribute('width')).toBe('14');
    expect(svg.getAttribute('height')).toBe('14');
    expect(svg.querySelector('path')).toBeInTheDocument();
    expect(svg.textContent).toBe('');
  });

  it('respects custom size and className', () => {
    const { container } = render(<Icon name="search" size={24} className="text-brand" />);
    const svg = container.querySelector('svg')!;
    expect(svg.getAttribute('width')).toBe('24');
    expect(svg.getAttribute('height')).toBe('24');
    expect(svg).toHaveClass('text-brand');
  });

  it('is hidden from assistive tech and not focusable', () => {
    const { container } = render(<Icon name="check" />);
    const svg = container.querySelector('svg')!;
    expect(svg).toHaveAttribute('aria-hidden', 'true');
    expect(svg).toHaveAttribute('focusable', 'false');
  });

  it('uses the shared rounded stroke style and currentColor', () => {
    const { container } = render(<Icon name="check" />);
    const svg = container.querySelector('svg')!;
    expect(svg).toHaveAttribute('stroke', 'currentColor');
    expect(svg).toHaveAttribute('stroke-width', '2');
    expect(svg).toHaveAttribute('stroke-linecap', 'round');
    expect(svg).toHaveAttribute('stroke-linejoin', 'round');
  });

  it('renders filled variants through independent semantic names', () => {
    const { container } = render(<Icon name="star-filled" />);
    expect(container.querySelector('path')).toHaveAttribute('fill', 'currentColor');
  });
});
