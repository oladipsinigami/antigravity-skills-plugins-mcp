# Anime.js v5 Advanced Modules & Migration Guide

Verified against `animejs@5.1.0` type declarations.

---

## Scroll Animations (`onScroll`)

Use `autoplay: onScroll({ ... })` to link playback or trigger animations based on scroll position.

```js
import { animate, createTimeline, onScroll } from 'animejs';

// One-shot / repeat entrance trigger
animate('.reveal', {
  y: [32, 0],
  opacity: [0, 1],
  duration: 700,
  ease: 'outExpo',
  autoplay: onScroll({
    target: '.reveal',
    enter: 'bottom-=80 top',
    leave: 'top bottom',
    repeat: false,
    // debug: true, // uncomment to visualize trigger lines
  }),
});

// Scroll-scrubbed timeline (sync: true, or damping number 0..1, or easing name)
const heroTl = createTimeline({
  autoplay: onScroll({
    target: '.hero-section',
    enter: 'top top',
    leave: 'bottom top',
    sync: 0.6,
  }),
});
heroTl
  .add('.hero-media', { scale: [1, 1.15] }, 0)
  .add('.hero-copy', { y: [0, -80], opacity: [1, 0] }, 0);
```

Useful `ScrollObserver` options:
- `container`: scroll container selector/element (defaults to viewport)
- `axis`: `'y'` (default) or `'x'`
- `sync`: `true` (direct scrub), number (smoothing factor), or easing string/function
- Callbacks: `onEnter`, `onLeave`, `onEnterForward`, `onLeaveForward`, `onEnterBackward`, `onLeaveBackward`, `onUpdate`, `onResize`, `onSyncComplete`

---

## FLIP Auto Layout Transitions (`createLayout`)

Smoothly animate DOM reordering, grid-to-list switches, filtering, and enter/exit states without animating layout properties directly.

```js
import { createLayout } from 'animejs';

const layout = createLayout('.card-grid', {
  children: '.card',
  duration: 500,
  ease: 'outExpo',
  enterFrom: { opacity: 0, scale: 0.9 },
  leaveTo: { opacity: 0, scale: 0.9 },
  swapAt: { opacity: 0.6 },
});

// Pattern 1: automatic before/after snapshot around mutation
function toggleGridColumns() {
  layout.update(() => {
    document.querySelector('.card-grid')?.classList.toggle('is-list');
  });
}

// Pattern 2: manual snapshot when DOM updates asynchronously (e.g. framework state)
function prepareUpdate() {
  layout.record();
}
function runAfterDomUpdate() {
  layout.animate({ duration: 450, ease: 'outQuint' });
}
```

Clean up with `layout.revert()` when tearing down.

---

## SVG Utilities (`svg` / `animejs/svg`)

```js
import { animate, svg } from 'animejs';

// 1. Line drawing (stroke-dashoffset handled automatically)
const lines = svg.createDrawable('.logo-stroke');
animate(lines, {
  draw: ['0 0', '0 1'],
  duration: 1400,
  ease: 'inOutSine',
});

// 2. Path morphing
animate('#shape-a', {
  d: svg.morphTo('#shape-b', 0.5), // optional precision
  duration: 900,
  ease: 'inOutQuad',
  loop: true,
  alternate: true,
});

// 3. Motion path (returns { translateX, translateY, rotate })
animate('.orbit-dot', {
  ...svg.createMotionPath('#orbit-track'),
  duration: 3000,
  ease: 'linear',
  loop: true,
});
```

---

## Typography (`text` / `animejs/text`)

### Split Text (`splitText`)
```js
import { animate, stagger, splitText } from 'animejs';

const split = splitText('.headline', {
  lines: { wrap: 'clip' },
  words: true,
  chars: false,
  accessible: true, // preserves screen-reader text
});

animate(split.lines, {
  y: ['100%', '0%'],
  duration: 750,
  delay: stagger(90),
  ease: 'outExpo',
});

// Revert DOM back to original HTML when done
// split.revert();
```

### Scramble Text (`scrambleText`)
Named charsets: `'lowercase'`, `'uppercase'`, `'numbers'`, `'symbols'`, `'braille'`, `'blocks'`, `'shades'`, or range syntax like `'A-Z'`, `'a-z0-9'`.

```js
import { animate, scrambleText } from 'animejs';

animate('.status-label', {
  textContent: scrambleText({
    text: 'SYSTEM ONLINE',
    chars: 'uppercase',
    from: 'left',       // 'left' | 'center' | 'right' | 'random' | 'auto'
    cursor: '_',        // boolean | number | string
    revealRate: 45,
    settleDuration: 320,
    seed: 42,           // deterministic sequence (required for HyperFrames)
    override: true,
  }),
});
```

---

## Interactive Physics (`createAnimatable` & `createDraggable`)

### Pointer / Magnetic Tracking (`createAnimatable`)
```js
import { createAnimatable } from 'animejs';

const follower = createAnimatable('.cursor-orb', {
  x: 350,
  y: 350,
  ease: 'out(3)',
});

window.addEventListener('pointermove', (e) => {
  follower.x(e.clientX);
  follower.y(e.clientY);
});

// Cleanup: follower.revert();
```

### Draggable UI (`createDraggable`)
```js
import { createDraggable, spring } from 'animejs';

const drag = createDraggable('.slider-knob', {
  container: '.slider-track',
  y: false,
  snap: 40,
  releaseEase: spring({ bounce: 0.25, duration: 450 }),
  onDrag: (self) => console.log(self.x),
  onSettle: (self) => console.log('settled at', self.x),
});

// Cleanup: drag.revert();
```

---

## v3 / v4 → v5 Migration Gotchas

| Deprecated v3 Syntax | Anime.js v5.1.0 Syntax |
|---|---|
| `anime({ targets: '.el', translateX: 100 })` | `animate('.el', { x: 100 })` |
| `easing: 'easeInOutQuad'` | `ease: 'inOutQuad'` |
| `direction: 'alternate'` | `alternate: true` |
| `direction: 'reverse'` | `reversed: true` |
| `anime.timeline({ easing: '...' })` | `createTimeline({ defaults: { ease: '...' } })` |
| `anime.stagger(50)` | `stagger(50)` (named import) |
| `anime.set('.el', { opacity: 0 })` | `utils.set('.el', { opacity: 0 })` |
| `anime.random(0, 100)` | `utils.random(0, 100)` |
| `strokeDashoffset: [anime.setDashoffset, 0]` | `draw: ['0 0', '0 1']` on `svg.createDrawable('.el')` |
| Manual `document.querySelectorAll` cleanup | `createScope({ root })` + `scope.revert()` |
