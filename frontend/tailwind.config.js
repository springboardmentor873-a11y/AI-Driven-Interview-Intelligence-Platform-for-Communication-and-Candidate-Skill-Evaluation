/** @type {import('tailwindcss').Config} */
const v = (name) => `rgb(var(--${name}) / <alpha-value>)`
// Strict 4px scale: key n = n x 4px. No half steps.
const spacing = { 0: '0px', px: '1px' }
for (const n of [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32, 36, 40, 48, 56, 64, 72, 80, 96]) spacing[n] = `${n * 4}px`

export default {
  // Hover styles only apply on devices that can hover.
  future: { hoverOnlyWhenSupported: true },
  content: ['./index.html', './src/**/*.{js,jsx}'],
  darkMode: ['class', '[data-theme="dark"]'],
  theme: {
    spacing,
    fontFamily: { sans: ['var(--font-ui)'], display: ['var(--font-display)'], mono: ['var(--font-mono)'], hash: ['var(--font-hash)'] },
    fontSize: {
      // Scale: 12 / 13 / 15 / 17 / 20 / 24 / 32 / 44, plus fluid KPI and hero numerals.
      xs: ['0.75rem', '1rem'], sm: ['0.8125rem', '1.25rem'], base: ['0.9375rem', '1.5rem'], lg: ['1.0625rem', '1.6rem'],
      xl: ['1.25rem', '1.6rem'], '2xl': ['1.5rem', '1.25'],
      '3xl': ['clamp(1.6rem, 1.2rem + 1.2vw, 2rem)', '1.15'], '4xl': ['clamp(2rem, 1.4rem + 1.8vw, 2.75rem)', '1.08'],
      display: ['clamp(2rem, 1.4rem + 1.8vw, 2.75rem)', '1.08'], '5xl': ['3rem', '1'], '6xl': ['3.75rem', '0.95'], '7xl': ['4.5rem', '0.92'],
      kpi: ['clamp(2.5rem, 2rem + 1.6vw, 3.25rem)', '0.95'], hero: ['clamp(5rem, 3.6rem + 4vw, 7.5rem)', '0.9'], title: ['clamp(2.25rem, 1.6rem + 2vw, 3.5rem)', '1.02'],
    },
    // Only one shadow exists: the float token for trays and popovers. Focus rings use the focus token.
    boxShadow: { float: 'var(--shadow-float)', primary: 'var(--shadow-primary)', focus: 'var(--focus-ring)', none: 'none' },
    borderRadius: { none: '0', sm: 'var(--radius-sm)', md: 'var(--radius-md)', lg: 'var(--radius-lg)', full: '9999px' },
    extend: {
      colors: {
        bg: v('bg'), surface: v('surface'), sunken: v('sunken'), raised: v('raised'), ink: v('ink'), muted: v('muted'), line: v('line'),
        'line-strong': v('line-strong'), accent: v('accent'), 'accent-ink': v('accent-ink'), 'accent-soft': v('accent-soft'),
        faint: v('faint'), record: v('record'), clay: v('clay'), 'clay-ink': v('clay-ink'), 'clay-soft': v('clay-soft'),
        band: v('band'), 'band-ink': v('band-ink'), 'band-muted': v('band-muted'), 'band-line': v('band-line'), 'paper-line': v('paper-line'), tile: v('tile'), 'tile-ink': v('tile-ink'),
        'ramp-1': v('ramp-1'), 'ramp-2': v('ramp-2'), 'ramp-3': v('ramp-3'), 'ramp-4': v('ramp-4'), 'ramp-5': v('ramp-5'),
        good: v('good'), 'accent-2': v('accent-2'), 'art-1': v('art-1'), 'art-2': v('art-2'), 'art-3': v('art-3'), 'art-4': v('art-4'),
        danger: v('danger'), 'danger-soft': v('danger-soft'), warning: v('warning'), 'warning-soft': v('warning-soft'),
      },
      transitionTimingFunction: { std: 'var(--ease)', out: 'var(--ease-out)' },
      transitionDuration: { fast: 'var(--dur-fast)', base: 'var(--dur-base)', slow: 'var(--dur-slow)' },
      maxWidth: { prose: '68ch', column: '720px' },
    },
  },
  plugins: [],
}
