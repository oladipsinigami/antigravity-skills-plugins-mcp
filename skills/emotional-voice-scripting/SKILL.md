---
name: emotional-voice-scripting
description: >-
  Rewrite, pace, normalize, and mark up narration, documentary, storytelling,
  trailer, podcast, explainer, or YouTube Shorts scripts so AI voice generation
  (TTS) sounds deeply human, natural, and emotionally expressive. Use this skill
  whenever the user wants to script for emotional voiceover, improve flat or
  robotic TTS delivery, add pacing or direction tags for Fish Audio
  (`s2.1-pro-free`, `s2-pro`, `s2.1-pro`, `s3-pro`, `s1`) or other TTS engines,
  or break a draft script into beat-by-beat voice generation copy ready for
  recording and Audacity/VST3 mastering.
---

# Emotional Voice Scripting

Turn flat, written-for-the-eye copy into beat-by-beat, emotionally directed scripts built for how text-to-speech (TTS) models actually breathe, stress words, and shift tone. Most TTS emotion comes from phrasing, rhythm, and punctuation—direction tags and generation parameters are subtle finishing touches, not crutches.

For engine-specific tag syntax, parameter presets, normalization rules, and worked examples, read [engine-tags-and-presets.md](./references/engine-tags-and-presets.md) before applying tags or recommending tuning values.

## Workflow

### 1. Establish Target Mood & Engine

- Infer the target mood, format, and TTS engine from the user's message and surrounding context.
- Default to **Fish Audio `s2.1-pro-free`** (S2–S3 bracket/XML direction syntax) when working in this environment unless the user names another model or platform.
- If the user targets a tagless TTS engine (or asks for clean copy usable anywhere), omit inline direction tags and rely solely on phrasing, rhythm, punctuation, and beat splits so raw brackets are never read aloud.
- Ask at most one brief clarifying question only when the emotional tone or intended audience is genuinely ambiguous and would completely change the rewrite (e.g., cold investigative mystery vs. warm uplifting tribute).

### 2. Map the Emotional Beats

Never feed a multi-minute script with shifting moods as one block—TTS models average out emotion over long passages and drift toward a monotone.

- Split anything longer than a single short paragraph into distinct **emotional beats** (e.g., `Beat 1: Quiet Hook` → `Beat 2: Calm Setup` → `Beat 3: Rising Tension` → `Beat 4: Reveal` → `Beat 5: Reflective Close`).
- Keep each beat focused on one cohesive emotional register so it can be generated separately with tailored `speed`, `temperature`, and `top_p` values.
- Plan **real edited silence** between beats (typically `0.3s`–`1.8s` depending on mood). Real silence in the edit hits harder and sounds cleaner than asking a TTS model to invent long pauses.

### 3. Rewrite for the Ear (Spoken-Word Pass)

TTS models derive most of their inflection from sentence structure and conversational cues:

- **Vary sentence length.** Build momentum with one or two medium setup sentences, then land the emotional payoff on a short two-to-six-word sentence. Uniform sentence lengths produce hypnotic, robotic cadence.
- **Use spoken contractions and pivots.** Prefer `didn't`, `wasn't`, `it's`, `you're`, and natural transitions (`"And the worst part?"`, `"Wait."`, `"Think about that."`) unless a deliberately cold, formal delivery serves the scene.
- **End-load the stressed word.** Voices naturally place pitch weight on the final content word before a comma, em-dash, or period. Arrange clauses so the word carrying the emotion lands at the end of the breath.
- **Trim mouth-clutter.** Break up stacked relative clauses, tongue-twisters, and parenthetical asides that force unnatural breathing or muddle the melody.
- **Preserve meaning and factual integrity.** Never fabricate quotes, inflate stakes, change dates/numbers, or invent dramatic claims that aren't in the source text. Sharpen delivery without distorting truth.

### 4. Direct Pacing & Breath with Punctuation

Use punctuation intentionally as your acting director:

- **Period `.`** — clean pitch drop and full breath. Use it to give heavy ideas room to land.
- **Comma `,`** — short breath with held tension. Use sparingly; too many commas create choppy, halting rhythm.
- **Em-dash `—`** — sharp beat, interruption, pivot, or reveal (*"She opened the door—and froze."*).
- **Ellipsis `...`** — hesitation, vulnerability, doubt, or trailing thought (*"I thought we had time... I was wrong."*). Limit to 1–2 per beat so the voice doesn't start slurring.
- **Question mark `?`** — genuine curiosity, disbelief, or challenge. Rhetorical questions reliably wake up a flat passage.
- **Single exclamation `!`** — occasional genuine warmth or urgency. Avoid `!!!` and ALL-CAPS shouting blocks, which often cause distortion, over-compression, or spelled-out letters.
- **Blank lines** — signal a full emotional reset between thoughts inside a beat.

### 5. Eliminate Spoken-Word Trip-Hazards

Ambiguous symbols, dates, and abbreviations trigger automated text normalization that frequently flattens emotional prosody or creates awkward stress. Rewrite critical instances in natural spoken form before generation (e.g., `"nineteen ninety-nine"`, `"four point two million dollars"`, `"versus"`). Check the normalization cheat sheet in [engine-tags-and-presets.md](./references/engine-tags-and-presets.md) for common cases.

### 6. Apply Direction Tags & Tuning Sparingly

Consult [engine-tags-and-presets.md](./references/engine-tags-and-presets.md) to match the exact syntax and parameter range for the target model:

- **Fish Audio `s3-pro` / `s2.1-pro` / `s2.1-pro-free` / `s2-pro`:** inline bracket tags (`[sigh]`, `[chuckle]`, `[whisper]`, `[pause]`) or wrapped spans (`<whisper>...</whisper>`).
- **Fish Audio legacy `s1`:** parenthetical cues placed immediately before the phrase (`(sighing)`, `(whispering)`).
- **Tagless / general TTS:** zero inline tags—rely on phrasing, punctuation, and beat separation.

Keep cues to **about one subtle tag per emotional beat**. Over-tagging causes theatrical overacting, artifacts, or sudden timbre jumps. Choose parameter presets per beat (`speed`, `temperature`, `top_p`) from the reference file rather than cranking expressiveness uniformly high.

### 7. Audio Production Handoff

Include concise practical guidance so the script turns into a strong master:

- **Match the base voice to the core mood.** Voice casting does most of the emotional heavy lifting; pick a `reference_id` whose natural register fits the primary tone before writing tags.
- **Generate beat-by-beat as `.wav`.** When calling `fish_generate_voice`, request `format: "wav"` (or an `output_path` ending in `.wav`) so each beat enters post-production uncompressed.
- **Edit real silence and master properly.** Stitch beats with intentional silence gaps, then hand off the `.wav` files to the `audacity-audio` plugin for cleanup, EQ, compression, and loudness mastering—never rely on destructive inline filter shortcuts.

## Pre-Delivery Self-Check

Before presenting the final script, verify:

- [ ] No unpunctuated run-on sentence exceeds ~22 words without a natural breath point.
- [ ] Direction tags match the target engine syntax and stay sparse (~1 per beat, never stacked back-to-back).
- [ ] Years, currency, decimals, symbols, and tricky abbreviations in emotional lines are spelled out cleanly.
- [ ] No `!!!`, ALL-CAPS shouting blocks, or excessive ellipses (`...`) remain.
- [ ] Emotional shifts happen across clear beat boundaries with no jarring, unmotivated mood jumps.
- [ ] All facts, numbers, and meanings match the user's original draft accurately.

## Output Template

Use this structure when delivering an emotionally rewritten script:

```markdown
### Voice Direction Summary
- **Target engine / model:** <e.g., Fish Audio `s2.1-pro-free` (or Tagless / General TTS)>
- **Suggested base voice vibe:** <e.g., calm, grounded baritone with slight warmth>
- **Emotional arc:** <e.g., Quiet Hook → Mounting Tension → Raw Reveal → Soft Close>

### Emotionally Scripted Copy

#### Beat 1 — <Beat Label>
- **Delivery:** Mood: <mood> | Speed: `<val>` | Temperature: `<val>` | Top-p: `<val>` | Pause after: `<val>`

> <Copy-paste-ready scripted text for this beat>

#### Beat 2 — <Beat Label>
- **Delivery:** Mood: <mood> | Speed: `<val>` | Temperature: `<val>` | Top-p: `<val>` | Pause after: `<val>`

> <Copy-paste-ready scripted text for this beat>

### Key Changes & Generation Tips
- <2–4 concise bullets explaining what changed, voice-casting tips, and real-silence / `.wav` handoff reminders>
```

When appropriate, finish by offering to generate a sample `.wav` take of one beat with `fish_generate_voice` so the user can audition the pacing and emotion directly.
