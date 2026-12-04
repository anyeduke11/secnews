# Frontend icon system

All functional UI icons use `primitives/Icon.tsx` and the semantic registry in this folder.

- Source: [Lucide](https://lucide.dev), ISC license
- Pinned upstream commit: `8e3f283942b76e31d97515695d2cc250db1f2fa4`
- Canvas: `24 × 24`
- Stroke: `2`, round caps and joins
- Color: `currentColor`
- Accessibility: decorative by default (`aria-hidden`, `focusable="false"`)

## Usage

```tsx
import { Icon } from '../primitives/Icon';

<Icon name="search" size={16} />
<Icon name="star-filled" size={13} className="text-brand" />
```

Use semantic names such as `search`, `arrow-right`, `check-circle`, or `alert-triangle`.
Do not add page-local SVGs for controls, navigation, status markers, or action icons.
Graphs, heatmaps, and other data-visualization SVG remain outside this system.

## Adding a glyph

1. Pick the matching official Lucide SVG from the pinned upstream commit.
2. Copy its inner markup into `IconGlyphs.tsx` without whitespace text nodes.
3. Add the semantic name to `iconNames.ts`.
4. Keep filled variants as independent names, for example `star` / `star-filled`.
5. Run `npx tsc --noEmit` and `npx vitest run src/primitives/Icon.test.tsx`.
