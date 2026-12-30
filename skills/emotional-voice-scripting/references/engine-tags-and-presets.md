# Engine Tags, Presets & Examples

Reference guide for [SKILL.md](../SKILL.md). Read this file when choosing direction tag syntax, setting generation parameters, normalizing spoken-word trip-hazards, or comparing before/after rewrites.

## Engine Syntax Matrix

| Engine / Model | Supported Direction Syntax | Example Cues | Rules & Watchouts |
| :--- | :--- | :--- | :--- |
| **Fish Audio `s3-pro` / `s2.1-pro` / `s2.1-pro-free` / `s2-pro`** | Inline bracket tags `[cue]` and wrapped XML-style spans `<cue>...</cue>` | `[sigh]`, `[chuckle]`, `[laugh]`, `[whisper]`, `[pause]`, `<whisper>don't look back</whisper>` | Use ~1 subtle cue per emotional beat. Avoid stacking tags back-to-back or inventing unsupported obscure tags. |
| **Fish Audio legacy `s1`** | Parenthetical cues immediately before the phrase | `(whispering)`, `(sighing)`, `(soft tone)`, `(excited)` | Do not mix bracket tags into `s1`. Keep cues concise and lowercase. |
| **Tagless / ElevenLabs / OpenAI / General TTS** | None — phrasing, rhythm, punctuation, and beat splits only | `—`, `...`, `.`, `?`, short landing lines, blank lines | Strip all `[tags]`, `<tags>`, and `(stage directions)` so the voice never reads them aloud literally. |

> **Why restraint matters:** Over-tagging pushes the voice into caricatured acting, unnatural breath artifacts, or abrupt timbre shifts between words. Let punctuation and sentence rhythm carry 80% of the emotion.

## Mood & Parameter Presets

Tune these starting values per beat in `fish_generate_voice` (or equivalent TTS controls). Always request `format: "wav"` when handing clips off to editing or `audacity-audio` mastering.

| Mood / Style | `speed` | `temperature` | `top_p` | Real Pause After Beat | Best For |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Documentary Suspense / Investigative** | `0.93–0.97` | `0.55–0.70` | `0.75–0.85` | `0.6–1.2s` | Cold opens, true crime, historical mysteries, evidence reveals |
| **Intimate / Emotional Reflection** | `0.88–0.94` | `0.65–0.80` | `0.80–0.90` | `0.8–1.5s` | Grief, personal memoirs, quiet endings, empathetic storytelling |
| **Warm Conversational Explainer** | `0.98–1.03` | `0.65–0.78` | `0.80–0.88` | `0.4–0.7s` | Video essays, educational YouTube, podcasts, product walkthroughs |
| **Urgent Hook / YouTube Short** | `1.03–1.08` | `0.75–0.88` | `0.85–0.92` | `0.2–0.5s` | First 5 seconds, high-energy Shorts, fast reveals |
| **Cinematic Trailer / Dramatic Turn** | `0.88–0.95` | `0.70–0.85` | `0.80–0.90` | `1.0–1.8s` | Major plot turns, title drops, high-stakes climaxes |
| **Calm Authority / Neutral Narration** | `0.96–1.00` | `0.40–0.55` | `0.70–0.80` | `0.5–0.8s` | Context bridges, timelines, technical clarity, sober reporting |

- **`chunk_length`:** Keep default unless a beat sounds choppy or rushes through punctuation; for longer single-mood narrative beats, values around `150–250` help keep cadence consistent.
- **Voice consistency:** Keep the same `reference_id` across beats in one piece; vary emotion through wording, punctuation, and small parameter shifts rather than jumping wildly between `temperature: 0.3` and `0.95`.

## Spoken-Word Normalization Cheat Sheet

Spell out trip-hazards on emotionally critical lines so normalization never flattens pitch or stresses the wrong syllable.

| Category | Written Form | TTS-Ready Spoken Form |
| :--- | :--- | :--- |
| **Years** | `1999`, `2008`, `1904` | `nineteen ninety-nine`, `two thousand eight`, `nineteen oh-four` |
| **Currency** | `$500`, `$4.2M`, `$1.5B` | `five hundred dollars`, `four point two million dollars`, `one point five billion dollars` |
| **Percentages** | `37.5%`, `0.2%` | `thirty-seven point five percent`, `zero point two percent` |
| **Decimals & Units** | `3.4 km`, `98.6°F`, `12 ms` | `three point four kilometers`, `ninety-eight point six degrees`, `twelve milliseconds` |
| **Abbreviations** | `vs.`, `approx.`, `e.g.`, `Dr.` | `versus`, `about` / `approximately`, `for example`, `Doctor` |
| **Symbols** | `&`, `/`, `~40`, `#1` | `and`, `or` / `out of`, `nearly forty`, `number one` |
| **Acronyms** | `NASA`, `FBI`, `SQL` | Leave as-is if pronounced as a word (`NASA`); spell out/phoneticize if models misread it (`F-B-I`, `sequel`) |

## Before → After Examples

### 1. Documentary Tension

**Flat draft:**
> In 1999, the company almost went bankrupt. The founder had only $500 left in the bank, and everyone told him to quit. He decided to make one last phone call that changed everything.

**Fish Audio S2–S3 tagged:**
> Nineteen ninety-nine. The company was days from dying.
>
> [sigh] Five hundred dollars left in the bank. That was it. Everyone around him said the same thing—walk away. Cut your losses.
>
> He didn't.
>
> Instead... he picked up the phone, dialed one last number, and made a call that changed everything.

**Tag-free punctuation-only:**
> Nineteen ninety-nine. The company was days from dying.
>
> Five hundred dollars left in the bank. That was it. Everyone around him said the same thing—walk away. Cut your losses.
>
> He didn't.
>
> Instead... he picked up the phone, dialed one last number, and made a call that changed everything.

### 2. Intimate Personal Story

**Flat draft:**
> I kept the letter in my jacket pocket for three years without opening it because I was afraid of what my sister wrote. When I finally read it on the train home, I realized she had forgiven me long ago.

**Fish Audio S2–S3 tagged:**
> For three years, I carried that letter in my jacket pocket. Never opened it. Not once.
>
> Because I was terrified of what she'd written.
>
> [sigh] Then one rainy Tuesday, on the train home... I finally broke the seal. And I realized something I'd wasted years running from. <whisper>She'd already forgiven me.</whisper>

**Tag-free punctuation-only:**
> For three years, I carried that letter in my jacket pocket. Never opened it. Not once.
>
> Because I was terrified of what she'd written.
>
> Then one rainy Tuesday, on the train home... I finally broke the seal. And I realized something I'd wasted years running from. She'd already forgiven me.

### 3. Short-Form Hook

**Flat draft:**
> Most people think airplanes fly because air moves faster over the top of the wing, which is called the equal transit time theory, and it is actually incomplete.

**Fish Audio S2–S3 tagged:**
> Almost everything you learned about how airplanes fly? It's wrong.
>
> Wait—you probably heard air has to rush over the top of the wing just to meet the air underneath at the exact same time. Sounds clean. Sounds smart.
>
> [chuckle] Problem is... air doesn't actually care about meeting up.

**Tag-free punctuation-only:**
> Almost everything you learned about how airplanes fly? It's wrong.
>
> Wait—you probably heard air has to rush over the top of the wing just to meet the air underneath at the exact same time. Sounds clean. Sounds smart.
>
> Problem is... air doesn't actually care about meeting up.
