# Design System: Liquid Glass

A modern, airy UI design inspired by frosted glass aesthetics with holographic iridescent accents. The design emphasizes depth through translucency, soft shadows, and animated light effects.

## Design Principles

1. **Light & Airy**: Pale blue-gray gradients with generous whitespace
2. **Frosted Glass**: Translucent surfaces with backdrop blur and soft shadows
3. **Holographic Accents**: Iridescent rainbow edge glows on key interactive elements
4. **iOS Native Feel**: SF-style line icons, system fonts, safe areas preserved
5. **Accessibility**: Respects `prefers-reduced-motion` for all animations

## Color Tokens

All colors are defined as CSS custom properties in `src/index.css`.

### Background

| Token | Light Mode | Dark Mode | Usage |
|-------|------------|-----------|-------|
| `--color-bg-gradient-start` | `#f0f4f8` | `#0f0f1a` | Top of page gradient |
| `--color-bg-gradient-end` | `#e8ecf1` | `#1a1a2e` | Bottom of page gradient |

### Glass Surfaces

| Token | Light Mode | Dark Mode | Usage |
|-------|------------|-----------|-------|
| `--glass-bg` | `rgba(255,255,255,0.65)` | `rgba(255,255,255,0.08)` | Standard glass surface |
| `--glass-bg-heavy` | `rgba(255,255,255,0.85)` | `rgba(255,255,255,0.12)` | More opaque glass |
| `--glass-border` | `rgba(255,255,255,0.8)` | `rgba(255,255,255,0.15)` | Glass inner border |
| `--glass-blur` | `20px` | `20px` | Backdrop blur amount |

### Text

| Token | Light Mode | Dark Mode | Usage |
|-------|------------|-----------|-------|
| `--text-primary` | `#1a1a2e` | `#f0f4f8` | Headings, important text |
| `--text-secondary` | `#6b7280` | `#9ca3af` | Body text, labels |
| `--text-tertiary` | `#9ca3af` | `#6b7280` | Muted text, placeholders |

### Accents

| Token | Value | Usage |
|-------|-------|-------|
| `--accent-primary` | `#0a84ff` | Links, interactive elements |
| `--accent-success` | `#30d158` | Success states |
| `--accent-danger` | `#ff453a` | Destructive actions, errors |

### Iridescent Palette

The holographic gradient uses these colors in sequence:

| Token | Value | Position |
|-------|-------|----------|
| `--iridescent-cyan` | `#22d3ee` | 0% |
| `--iridescent-teal` | `#2dd4bf` | 25% |
| `--iridescent-violet` | `#a78bfa` | 50% |
| `--iridescent-pink` | `#f472b6` | 75% |
| `--iridescent-peach` | `#fb923c` | 100% |

## Spacing & Radii

| Token | Value | Usage |
|-------|-------|-------|
| `--radius-sm` | `12px` | Small components |
| `--radius-md` | `16px` | Medium components |
| `--radius-lg` | `24px` | Cards, sheets |
| `--radius-xl` | `32px` | Large containers |
| `--radius-full` | `9999px` | Pills, buttons |

## Component Classes

### Glass Surfaces

```css
.glass          /* Standard translucent surface */
.glass-heavy    /* More opaque glass */
.glass-card     /* Card with rounded corners */
.glass-pill     /* Pill-shaped (full radius) */
```

### Buttons

```css
.btn            /* Base button styles */
.btn-primary    /* Cyan-teal gradient */
.btn-secondary  /* Glass background */
.btn-danger     /* Red gradient */
.btn-apple      /* Sign in with Apple (black/white per HIG) */
```

### Iridescent Effects

```css
.iridescent-glow           /* Static rainbow glow behind element */
.iridescent-glow-animated  /* Animated pulsing glow */
```

### Orb Button (Start/Stop)

The main interaction button is a frosted glass orb with:

1. **Glass surface**: Translucent white with blur
2. **Inner gradient bloom**: Soft cyan-teal-violet radial gradient
3. **Outer iridescent rim**: Rainbow glow that animates when active

```css
.orb-button         /* Base orb styles */
.orb-button.active  /* Red variant with animated glow */
```

## Animation Guidelines

All animations respect `prefers-reduced-motion`:

| Animation | Duration | Timing | Reduced Motion |
|-----------|----------|--------|----------------|
| Orb glow pulse | 2.5s | ease-in-out | Static 50% opacity |
| Orb pulse ring | 2s | cubic-bezier | Hidden |
| Iridescent pulse | 3s | ease-in-out | Static 50% opacity |
| Button press | 0.1s | ease | Same |

## Dark Mode

Dark mode automatically activates based on `prefers-color-scheme: dark`. Key differences:

- Background becomes deep blue-black gradient
- Glass surfaces use lighter overlays on dark background
- Text colors invert (light on dark)
- Iridescent accents remain vibrant

## iOS Integration

### Safe Areas

The design preserves iOS safe areas:

```css
--safe-area-top: env(safe-area-inset-top);
--safe-area-bottom: env(safe-area-inset-bottom);
```

### Tab Bar

The tab bar is a frosted glass surface that sits above the safe area:

```css
.tab-bar {
  height: calc(52px + var(--safe-area-bottom));
  padding-bottom: var(--safe-area-bottom);
}
```

### Action Sheets

iOS-style bottom sheets with:

- Frosted glass background
- Spring animation (`cubic-bezier(0.32, 0.72, 0, 1)`)
- Proper safe area padding

## Typography

The design uses the iOS system font stack:

```css
font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", 
  "SF Pro Display", "Helvetica Neue", system-ui, sans-serif;
```

## Icons

All icons are SF-Symbols-style line icons (24x24, stroke width 1.5):

- Home: House outline
- Today: Clipboard list
- Settings: Gear
- Location: Map pin
- Save: Bookmark

## Usage Examples

### Glass Card

```jsx
<div className="glass-card p-4">
  <h2 style={{ color: 'var(--text-primary)' }}>Title</h2>
  <p style={{ color: 'var(--text-secondary)' }}>Content</p>
</div>
```

### Primary Button

```jsx
<button className="btn btn-primary">
  Get Started
</button>
```

### Iridescent Highlight

```jsx
<div className="glass-card iridescent-glow">
  Featured content
</div>
```

## File Structure

```
frontend/src/
├── index.css           # All design tokens and base styles
├── components/
│   ├── TabBar.tsx      # Frosted glass navigation
│   ├── StartStopButton.tsx  # Orb button with glow
│   └── ...
└── pages/
    ├── LoginPage.tsx   # Glass form inputs
    ├── HomePage.tsx    # Orb + stats cards
    └── ...
```
