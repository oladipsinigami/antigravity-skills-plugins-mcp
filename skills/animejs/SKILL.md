---
name: animejs
description: >-
  Integrate Anime.js v5 (v5.1.0 installed globally) into any web app, React/Next.js/Vue/Svelte/Astro
  project, vanilla HTML page, Three.js scene, or HyperFrames video composition. Use whenever the user
  asks to add animations, motion, micro-interactions, staggered entrances, timelines, scroll-linked
  effects (`onScroll`), FLIP layout transitions (`createLayout`), SVG line drawing/morphing/motion
  paths, split or scramble text animations, spring physics, draggable UI, WAAPI hardware-accelerated
  animations, or mentions Anime.js / `animejs`, even if they only describe the motion they want.
---

# Anime.js v5 Integration Skill

Local global install verified on this machine:
- **Package:** `animejs@5.1.0`
- **Path:** `C:\Users\USER\AppData\Local\Programs\nodejs\node_modules\animejs`
- **Prebuilt bundles:** `dist\bundles\anime.esm.min.js` and `dist\bundles\anime.umd.min.js`

Always author **Anime.js v5** ESM APIs — never legacy v3 syntax (`anime({ targets, easing, direction })`, `anime.timeline()`, `anime.stagger()`).

## Integration Decision Matrix

| Project Type | How to Install / Load | Import Style |
|---|---|---|
| **Bundler / Node app** (React, Next.js, Vite, Vue, Svelte, Astro) | Run `npm.cmd i animejs` (PowerShell blocks `npm.ps1` — use `npm.cmd`) or run [stage-animejs.ps1](./scripts/stage-animejs.ps1) with `-Mode npm`. | `import { animate, createTimeline, createScope } from 'animejs';` or subpath imports for smaller bundles. |
| **Plain HTML / No bundler / HyperFrames** | Copy local pre-installed bundle via `powershell -ExecutionPolicy Bypass -File "C:\Users\USER\.gemini\config\skills\animejs\scripts\stage-animejs.ps1" -TargetDir "<dir>" -Mode esm` (or `-Mode umd`). | `import { animate } from './anime.esm.min.js';` (zero CDN dependency). |
| **Quick prototype (CDN)** | Load directly from jsDelivr. | `import { animate } from 'https://cdn.jsdelivr.net/npm/animejs@5/dist/bundles/anime.esm.min.js';` |
| **Three.js / WebGL** | Install `animejs` alongside `three` (`>=0.150.0`). | `import { threeAdapter, getInstances, commitChanges } from 'animejs/adapters/three';` |

### Subpath Exports (Tree-Shaking)
`animejs/animation` · `animejs/timeline` · `animejs/timer` · `animejs/animatable` · `animejs/draggable` · `animejs/scope` · `animejs/events` · `animejs/layout` · `animejs/easings` · `animejs/easings/spring` · `animejs/utils` · `animejs/svg` · `animejs/text` · `animejs/waapi` · `animejs/engine` · `animejs/adapters/three`

## Quick Workflow

1. **Detect project setup:** Check for `package.json`, framework (`react`, `next`, `vue`, `svelte`, `astro`, `three`), TypeScript, or HyperFrames (`data-composition-id`).
2. **Add Anime.js v5:** Run `npm.cmd i animejs` inside bundler projects, or copy `anime.esm.min.js` / `anime.umd.min.js` locally using [stage-animejs.ps1](./scripts/stage-animejs.ps1).
3. **Read the matching reference before writing code:**
   - Framework lifecycle, cleanup, Three.js, or HyperFrames deterministic rules → [references/frameworks.md](./references/frameworks.md)
   - Scroll (`onScroll`), FLIP (`createLayout`), SVG (`createDrawable`, `morphTo`, `createMotionPath`), typography (`splitText`, `scrambleText`), `createAnimatable`, `createDraggable`, or v3/v4 → v5 migration → [references/advanced-modules.md](./references/advanced-modules.md)
4. **Wrap UI animations in `createScope`** with `mediaQueries: { reduceMotion: '(prefers-reduced-motion: reduce)' }` and call `scope.revert()` on unmount.
5. **Verify:** Run the project build/typecheck (`npm.cmd run build` or `tsc --noEmit`) or preview the page; for HyperFrames, verify seek-safety with `hyperframes check` and `hyperframes keyframes`.

## Core v5.1.0 API Reference

```js
import {
  animate,
  createTimeline,
  createTimer,
  createScope,
  createAnimatable,
  createDraggable,
  createLayout,
  onScroll,
  stagger,
  spring,
  waapi,
  svg,
  text,
  utils,
} from 'animejs';

// Basic animation (returns JSAnimation)
animate('.card', {
  y: [24, 0],
  opacity: [0, 1],
  duration: 650,
  delay: stagger(60, { from: 'first' }),
  ease: 'outExpo',
  loop: false,
  alternate: false,
});

// Timeline sequencing
const tl = createTimeline({
  defaults: { duration: 500, ease: 'outCubic' },
  autoplay: true,
});
tl.label('intro')
  .add('.hero-title', { y: [30, 0], opacity: [0, 1] })
  .add('.hero-sub', { y: [20, 0], opacity: [0, 1] }, '-=300')
  .add('.hero-cta', { scale: [0.92, 1], opacity: [0, 1] }, 'intro+=350')
  .call(() => console.log('done'));

// Spring physics (perceived duration/bounce OR physical params)
animate('.modal', {
  scale: [0.94, 1],
  opacity: [0, 1],
  ease: spring({ bounce: 0.25, duration: 550 }),
});

// WAAPI hardware-accelerated animation (compositor thread)
waapi.animate('.badge', {
  transform: ['translateY(0px)', 'translateY(-6px)'],
  duration: 900,
  loop: true,
  alternate: true,
  ease: 'inOutSine',
});
```

### Non-Negotiable Quality Rules
- **Compositor-first:** Animate `x`, `y`, `scale`, `rotate`, `opacity`, and `clipPath`. Never animate `top`/`left`/`width`/`height` directly — use `createLayout` for FLIP transitions.
- **Reduced motion:** Always honor `(prefers-reduced-motion: reduce)` inside `createScope` — jump to end states (`duration: 0` or `utils.set`) instead of disabling visibility.
- **No memory leaks:** Return `() => scope.revert()` in React `useEffect`, Vue `onUnmounted`, or Svelte `$effect` cleanup.
- **HyperFrames rule:** When building HyperFrames videos, **never** use `autoplay: true`, `onScroll`, `Date.now()`, unseeded `Math.random()`, or infinite loops. Always create synchronously with `autoplay: false` and push every instance to `window.__hfAnime`.
- **PowerShell rule on Windows:** Always invoke `npm.cmd` (not `npm`) and run helper scripts with `powershell -ExecutionPolicy Bypass -File ...`.

## Helper Script

```powershell
# Copy ESM bundle into ./vendor/ (zero network, offline/HyperFrames safe)
powershell -ExecutionPolicy Bypass -File "C:\Users\USER\.gemini\config\skills\animejs\scripts\stage-animejs.ps1" -TargetDir ".\vendor" -Mode esm

# Copy UMD bundle into ./vendor/
powershell -ExecutionPolicy Bypass -File "C:\Users\USER\.gemini\config\skills\animejs\scripts\stage-animejs.ps1" -TargetDir ".\vendor" -Mode umd

# Install animejs via npm inside an existing Node project
powershell -ExecutionPolicy Bypass -File "C:\Users\USER\.gemini\config\skills\animejs\scripts\stage-animejs.ps1" -TargetDir "." -Mode npm
```
