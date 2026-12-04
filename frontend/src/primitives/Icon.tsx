/**
 * Canonical UI icon entry point.
 *
 * Glyphs are pinned Lucide SVGs (ISC), rendered locally with no runtime request.
 * Keep all UI icons behind this component so size, stroke and accessibility stay consistent.
 */
import type { CSSProperties } from 'react';
import { ICON_GLYPHS } from '../components/icons/IconGlyphs';
import type { IconName } from '../components/icons/iconNames';

export interface IconProps {
  name: IconName;
  size?: number;
  className?: string;
  style?: CSSProperties;
  strokeWidth?: number;
}

export function Icon({
  name,
  size = 14,
  className,
  style,
  strokeWidth = 2,
}: IconProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      className={className}
      style={style}
    >{ICON_GLYPHS[name]}</svg>
  );
}
