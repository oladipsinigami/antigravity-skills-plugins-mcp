---
name: video-editing-craft
description: Apply 22 verified pacing, motion, sound design, and launch-video editing choices during scripting, Blender/HyperFrames assembly, sound mixing, and cut review.
---

# Video Editing Craft (4-Pass Runbook)

Reusable editing playbook distilled from 22 creator, documentary, and launch-video references. Apply in order during scripting, Blender/HyperFrames assembly, FFmpeg audio mixing, and pre-export review.

For full per-video evidence, timestamps, access status, and exact cut comparisons, read [22_editing_patterns.md](./references/22_editing_patterns.md).

## Pass 1 — Pacing & Story (`#01–#05`)
- **Compress actions (`#01`)**: Shoot/render 3+ angles of one action, trim to equal short lengths, and cut out repeated steps while keeping the **same object** anchored in view (`cabinet → kettle → mug → sip`).
- **Hit the beat with the action, not just the cut (`#02`)**: Cut slightly early so the physical peak (drop, head turn, step, eyebrow raise) lands *on* the beat — pair direction-matched exits/entries (`right-to-left → right-to-left`) with one surprise rhythm break.
- **Land a joke or twist by breaking a steady cadence (`#03`)**: Lock a fast whip-pan + monotone noun-list tempo (~`0.75s`/shot), then break it with a **zero-blur dead-still axial punch-in hold** (`1.0–2.25s`, e.g., laundry basket / cables / blinds) and flat self-interruption while the **groove keeps rolling**. Save true `<-35dB` silences (`0.18–0.41s`) for act/wall resets, not individual punchlines.
- **Test every pause for meaning & emotion (`#04`)**: Cut dead air first, then **restore** pauses where silence carries lived emotion (`1.38s` sigh + `5.1s` pause w/ raw breath & gear rustle; Murch / Schoonmaker: emotion > continuity). Hold a **sparse, non-swelling ambient pad** gently underneath (no score swell, no black mute) and keep unpolished moments when authenticity outweighs invisible craft.
- **Earn the next beat & pass the muted-scroll test (`#05`)**: Let Beat 1 create the exact friction Beat 2 solves — even with zero cuts (`play AC/DC loud → lower 50% by voice → open Stripe dashboard`, *"beats, not cuts"*). On social feeds, watch the first 3s **muted** so visual hook + action read instantly.

## Pass 2 — Motion & Visual Focus (`#06–#11`)
- **Motivate camera moves & transitions (`#06`)**: Treat transitions as direction, never decoration. Lead a whip-pan or push-in with an **audio cue** (e.g., notification chime) that gives the viewer a reason to look *before* the camera moves.
- **Anchor match cuts on one exact coordinate (`#07`)**: Pin the recurring shape (circle, tire, emblem, portal) to the exact same screen pixel across rapid 4-frame holds; use 1-frame inverted circular masks and rotation with 180° shutter motion blur to glue wildly different locations.
- **Shape inverted speed ramps & smooth plateaus (`#08`)**: In AE's `Time Remap` **Value Graph** (not Speed Graph), replace the default S-curve with an **inverted fast–slow–fast plateau** (steep entry + nearly horizontal slow-mo hero hold + steep exit, matching outgoing/incoming tangents across cuts). Precede drops with a brief title ease-hold + black cutout gap, mask direction-flipped cuts (`1–2f` flash/slash/blink/tile wipe), and **3× interpolate** (`FlowFrames` RIFE 4.6: `71.928 → 23.976 fps`) so plateaus never stutter.
- **Make flash transitions feel physically lit (`#09`)**: Never slam pure `#FFFFFF` across a cut. Build a 4-track stack around the cut: `V1` hard cut; `V2` 1-frame warm off-white **`#ece3e1`** Solid Color at `100%` backing; `V3` 1-frame duplicate of the **outgoing** clip set to **`Exclusion`** (`100%` — **preferred over `Difference`**, which adds green/teal fringes on monochrome/graded skin tones); `V4` keyframed `#ece3e1` translucent veil (`0%` over the invert → **`80.92%` (`~81%`)** peak on incoming frame 1 → `0%`). Preceding 5-frame luminance lift adds snap; verified effective even in **dead silence** (no SFX required).
- **Lock silhouettes & stage staggered before/after repairs (`#10`)**: Keep exact flat side-view silhouette, baseline, and halftone *on the subject only* across same-thread generations (4-color palette, `23.98/24 fps`, shared grid container). Transform **in-place with zero cut** via **4 staggered cursor-click + red-ring wipes synced to mechanical click/pop SFX** (continuous VO L/J-cut), then hard-cut out on **peak motion/velocity** (no dead hold).
- **Mute neighbors to spotlight one hue (`#11`)**: Drop global saturation / Color Boost slightly (e.g., `-2`), build dense contrast (`Lift`/`Gamma`/shadows), then pull **only 1–2 story hues** back up with `Hue vs Sat` (and dial grain lower on wides, slightly higher on close-ups).

## Pass 3 — Sound Design (`#12–#16`)
- **Run the solo-SFX audit (`#12`)**: Group risers, whooshes, impacts, and clicks by role; **mute voice and music** and cut any effect that fights the action or crowds another layer.
- **Drop the music for real sound & silence (`#13`)**: Fade the music track out into clean empty gaps (*"let the scene breathe"*) so ambience/foley carries pivotal beats — scan score waveforms visually for builds and dynamic valleys.
- **Glue uneven cuts with one steady pulse (`#14`)**: Lay a subtle click/pulse with an EQ Band 4 high-frequency roll-off (`~3.5k–4.9k`) underneath rapid montage cuts. If one cut lands 1 frame short, keep the **audio pulse steady** (shift the audio clip slightly rather than stuttering the rhythm).
- **Apply reverb only to the tail (`#15`)**: Keep dry tracks crisp and punchy; duplicate *only the clipped ending* onto a dedicated Studio Reverb bus (large room size/decay, upper-third wet) so music/SFX roll off gracefully instead of stopping with a harsh chop.
- **Bridge multi-angle moves with one unbroken sound (`#16`)**: Start each short whoosh *just before* the cut, align the **audio peak with the peak motion in frame**, and stretch the main whoosh/pass-by across all 3 angles of one move (e.g., approach → wheel CU → departure).

## Pass 4 — Launch Scripts, Texture & Graphics Layers (`#17–#22`)
- **Open simple, emotional, and transformation-first (`#17`)**: Write for a busy brain ("babushka test"). Ask 5 discovery questions first, lead with *relief from suffering* or *substantive facts*, turn one clear promise into a memorable story, and put the 1-sentence pain/fact/money hook in the tagline.
- **Add real analog texture only where legibility holds (`#18`)**: Instead of faking grain on digital screenshots, print/scan hero callouts when appropriate — and treat any AI-generated shots with matching grain, subtle chromatic aberration, and frame rate so they blend with archival/handmade footage. Always do the fresh non-editor viewing test.
- **Pair restraint & motion-led symbolism (`#19`)**: Motion inside the frame drives emotion; build around a few deep recurring visual motifs (or wider callbacks that reveal new context). Voiceover is optional when sharp kinetic type + music + pacing earn every word.
- **Build the audio bed, sandwich AI shots & taste-check early (`#20`)**: Lock song/SFX/VO first (`3a–3d`), over-source clips, sandwich AI/Veo shots between real archival footage with subtle grain/film-burn `Overlay` glue, and get early feedback (*"what actually sucks?"*). When jumping locations, cut mid-gesture.
- **Separate footage from HUD/graphics layers (`#21`)**: Build HUDs, lower thirds, tickers, counters, and badges in Figma/HyperFrames on independent upper tracks (`V3–V5`) — never baked into base footage — so copy/stats swap without re-rendering, and open hooks dead-simple (never jargon like *"payment processing"*).
- **Earn the milestone counter, then hold (`#22`)**: Build fast through rhythmic, unified-texture cuts (`B&W + shared grain + consistent aspect/speed`), then cut hard to stark contrast right before the target figure (`$1,999,999,998 → $2,000,000,000`), punch one clean VO/SFX line (*"Always bet on yourself"*), and **hold the final figure & mark steady**.

## Cut Diagnostic Lookup Table

| Symptom in your edit | Missing choice | Quick test | Fix |
|---|---|---|---|
| Sequence feels sluggish or repetitive | `#01` Action compression | Count how many frames repeat the same step | Trim to 3 equal-length micro-shots anchored on one object |
| Cuts feel mechanical even "on the beat" | `#02` Action-on-beat | Watch with music loud; does the *peak* hit the snare? | Slip clip 2–6 frames early so impact hits the beat |
| Montage loses energy / viewers tune out | `#02` / `#03` / `#13` | Check if every cut is identical duration & volume | Add one abrupt break, silence drop, or deadpan pause |
| Emotional scene feels rushed/hollow | `#04` Meaning pause | Toggle cut pause vs restored silence | Put silence back anywhere cutting changes emotion/meaning |
| Social clip gets scrolled past muted | `#05` Muted-scroll test | Play first 3s at 0% volume on phone scale | Front-load unmistakable visual subject + bold promise |
| Transitions feel slapped-on / "templatey" | `#06` Audio-motivated move | Mute transitions; does camera motion still make sense? | Remove decorative preset; cue look with sound before pan |
| Before/after or match cut jars the eye | `#07` / `#10` Coordinate lock | Freeze frames `t-1` and `t+1` and overlay outlines | Lock anchor pixel/silhouette & match palette/fps |
| Flash cut blinds viewers or looks digital | `#09` Translucent flash | Step frame-by-frame through flash peak | Use `#ece3e1` at `80.92%` (`~81%`) peak on `V4` (`0% → 81% → 0%`) over `V2` 1f `#ece3e1` `100%` backing + `V3` 1f outgoing **`Exclusion`** invert (avoid `Difference` fringes) |
| Image looks flat or viewer doesn't know where to look | `#11` Selective hue pop | Squint at frame; does 1 color/subject win? | Lower Color Boost (`-2`), boost only 1–2 hues via `Hue vs Sat` |
| Audio mix sounds muddy or cluttered | `#12` / `#15` Solo SFX + tail reverb | Mute VO & music; listen only to SFX bus | Delete fighting SFX; move reverb to clipped track endings only |
| Hard music stop sounds broken/amateur | `#15` Tail-only reverb | Solo the cut boundary | Copy last tail beat onto dedicated high-decay Reverb track |
| Fast multi-angle cuts feel choppy | `#14` / `#16` Pulse / sound bridge | Play cut audio-only | Add low-passed steady pulse or 1 unbroken peak-aligned whoosh |
| Hard-coded numbers force full re-renders | `#21` Layered graphics | Try changing one stat/price | Move text/HUD/badges to HyperFrames or upper overlay track |
| Climax stat blurs past without landing | `#22` Counter-to-hold | Pause right after peak number appears | Cut hard to minimal background, land figure, hold steady |

## Studio Integration Notes
- **Blender (`blender` MCP)**: Keyframe camera/object peaks to `timing.json` beat markers (`#02`, `#08`), export clean passes without baked UI text (`#21`), and keep recurring shapes aligned to exact screen coordinates (`#07`, `#10`).
- **HyperFrames (`hf_project/`)**: Store lower thirds, tickers, counters (`#22`), and badges on separate DOM/overlay layers (`#21`) and mute secondary colors via CSS filters/tokens (`#11`).
- **FFmpeg / Audio Mixing**: Audit SFX solo (`#12`), insert silence/music dropouts (`#13`), apply tail-only reverb (`#15`), then finish with `ffprobe` + `ebur128` (`~-14 LUFS`) inside `studio-multimodal-qa`.
