# Anime.js v5 Framework & Runtime Integration Templates

All snippets use verified `animejs@5.1.0` exports and clean up properly via `createScope`.

---

## React 18 / 19 & Next.js (App Router)

Add `'use client';` at the top of any Next.js component that uses Anime.js. Always wrap animations in `createScope({ root })` and call `scope.revert()` in the `useEffect` cleanup so React StrictMode double-mounts never duplicate tweens or leave stale inline styles.

```tsx
'use client';

import { useEffect, useRef } from 'react';
import { animate, createScope, stagger, spring, type Scope } from 'animejs';

export function FeatureCards() {
  const rootRef = useRef<HTMLDivElement | null>(null);
  const scopeRef = useRef<Scope | null>(null);

  useEffect(() => {
    if (!rootRef.current) return;

    const scope = createScope({
      root: rootRef.current,
      mediaQueries: {
        reduceMotion: '(prefers-reduced-motion: reduce)',
        isDesktop: '(min-width: 768px)',
      },
    }).add((self) => {
      if (!self) return;
      const { reduceMotion, isDesktop } = self.matches;

      animate('.card', {
        y: reduceMotion ? 0 : [isDesktop ? 28 : 16, 0],
        opacity: [0, 1],
        duration: reduceMotion ? 0 : 650,
        delay: reduceMotion ? 0 : stagger(70),
        ease: 'outExpo',
      });

      // Register callable action for event handlers
      self.add('pulseCard', (selector: string) => {
        if (reduceMotion) return;
        animate(selector, {
          scale: [1, 1.04, 1],
          ease: spring({ bounce: 0.35, duration: 420 }),
        });
      });
    });

    scopeRef.current = scope;
    return () => {
      scope.revert();
      scopeRef.current = null;
    };
  }, []);

  return (
    <div ref={rootRef} className="grid gap-4 md:grid-cols-3">
      <div className="card" onClick={() => scopeRef.current?.methods.pulseCard?.('.card-1')}>
        Card 1
      </div>
    </div>
  );
}
```

---

## Vue 3 (`<script setup>`)

```vue
<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue';
import { animate, createScope, stagger, type Scope } from 'animejs';

const rootEl = ref<HTMLElement | null>(null);
let scope: Scope | null = null;

onMounted(() => {
  if (!rootEl.value) return;
  scope = createScope({
    root: rootEl.value,
    mediaQueries: { reduceMotion: '(prefers-reduced-motion: reduce)' },
  }).add((self) => {
    const reduce = self?.matches.reduceMotion;
    animate('.item', {
      y: reduce ? 0 : [20, 0],
      opacity: [0, 1],
      duration: reduce ? 0 : 600,
      delay: reduce ? 0 : stagger(55),
      ease: 'outQuint',
    });
  });
});

onUnmounted(() => {
  scope?.revert();
  scope = null;
});
</script>

<template>
  <section ref="rootEl">
    <div class="item">One</div>
    <div class="item">Two</div>
  </section>
</template>
```

---

## Svelte 5 (Runes)

```svelte
<script lang="ts">
  import { animate, createScope, stagger } from 'animejs';

  let root: HTMLElement | null = $state(null);

  $effect(() => {
    if (!root) return;
    const scope = createScope({
      root,
      mediaQueries: { reduceMotion: '(prefers-reduced-motion: reduce)' },
    }).add((self) => {
      const reduce = self?.matches.reduceMotion;
      animate('.row', {
        x: reduce ? 0 : [-18, 0],
        opacity: [0, 1],
        duration: reduce ? 0 : 500,
        delay: reduce ? 0 : stagger(45),
        ease: 'outQuart',
      });
    });

    return () => scope.revert();
  });
</script>

<div bind:this={root}>
  <div class="row">Alpha</div>
  <div class="row">Beta</div>
</div>
```

---

## Vanilla HTML (Local Vendored ESM / UMD)

Stage the pre-installed bundle locally using `scripts/stage-animejs.ps1`:

### ESM (`-Mode esm`)
```html
<script type="module">
  import { animate, createTimeline, stagger } from './vendor/anime.esm.min.js';

  animate('.box', {
    y: [20, 0],
    opacity: [0, 1],
    delay: stagger(80),
    duration: 600,
    ease: 'outExpo',
  });
</script>
```

### UMD (`-Mode umd`)
```html
<script src="./vendor/anime.umd.min.js"></script>
<script>
  const { animate, createTimeline, stagger } = anime;
  animate('.box', {
    rotate: { from: -90 },
    opacity: [0, 1],
    delay: stagger(60),
    duration: 700,
    ease: 'outQuint',
  });
</script>
```

---

## Three.js / WebGL (`animejs/adapters/three`)

Requires `three >= 0.150.0`.

```ts
import * as THREE from 'three';
import { animate, stagger } from 'animejs';
import { threeAdapter, getInstances, commitChanges } from 'animejs/adapters/three';

// Side-effect registers the adapter (keeping reference ensures bundler retains it)
void threeAdapter;

// Animate a single Mesh
animate(mesh.position, {
  y: [0, 1.5],
  duration: 1200,
  ease: 'inOutSine',
  loop: true,
  alternate: true,
});

// Animate InstancedMesh / BatchedMesh instances
const instanced = new THREE.InstancedMesh(geom, mat, 25);
const targets = getInstances(instanced).filter((t): t is NonNullable<typeof t> => t !== null);

animate(targets, {
  y: [0, 2],
  delay: stagger(40),
  duration: 800,
  ease: 'outBack',
  onUpdate: () => commitChanges(instanced),
});
```

---

## HyperFrames Deterministic Video Compositions

When integrating Anime.js inside a **HyperFrames** composition (see also the `hyperframes-keyframes` skill):
1. Create every animation/timeline **synchronously** at page load (or inside `document.fonts.ready`).
2. Set **`autoplay: false`** on every `animate()`, `createTimeline()`, and `createTimer()`.
3. Keep all durations and `loop` counts **finite**.
4. Push every root animation/timeline instance to **`window.__hfAnime`** so the HyperFrames renderer seeks it frame-deterministically.
5. Pass a fixed **`seed`** to `scrambleText({ seed: 42 })`.
6. **Never** use `onScroll`, `Date.now()`, `performance.now()`, unseeded `Math.random()`, hover handlers, or unregistered `requestAnimationFrame` loops.

```js
window.__hfAnime = window.__hfAnime || [];

const tl = createTimeline({
  autoplay: false,
  defaults: { duration: 600, ease: 'outExpo' },
});

tl.add('.title', { y: [40, 0], opacity: [0, 1] }, 0)
  .add('.subtitle', { y: [24, 0], opacity: [0, 1] }, 220);

window.__hfAnime.push(tl);
```
