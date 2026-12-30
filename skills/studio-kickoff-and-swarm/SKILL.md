---
name: studio-kickoff-and-swarm
description: Drill requirements into a tight production spec, then parallelize multi-act documentary, Blender, HyperFrames, research, and Shorts production using run_workflow or /swarm.
---

# Studio Kickoff & Parallel Execution

Turn raw documentary, Blender, or ad ideas into a locked spec and execute independent acts in parallel instead of burning sequential Neon (High) turns.

## Phase 1 — 5-Question Drilling Gate

Before writing scripts, Blender code, or HyperFrames HTML, clarify these five items (use `ask_question` or `/grill-me` when ambiguous):

1. **Format**: long-form documentary, Shorts batch, Blender 3D animation, or promo ad?
2. **Runtime & Aspect Ratio**: target length and `16:9` vs `9:16` (or both)?
3. **Audience & Tone**: target viewer, pacing, editorial stance (evidence-led, investigative, narrative, reverence)?
4. **Visual Pipeline**: archival B-roll (`broll` MCP / Wikimedia / Internet Archive), Blender 3D (`blender` MCP), HyperFrames HTML/CSS, Nano Banana (`image-generator`), and/or Craft Flow (`craft-flow_studio` MCP)?
5. **Rights & Deadline**: strict archive/CC-only vs allowed labelled reconstructions, and target delivery window?

**Gate Output** (create before spawning parallel workers):
- `<project>/brief.md` — concise locked spec (format, runtime, aspect, tone, pipeline, rights rule, exclusions).
- `<project>/timing.json` — beat/act skeleton with IDs, rough durations, and assigned visual layer per beat.

## Phase 2 — Choose the Parallel Engine

### Option A: `run_workflow` (Structured Fan-Out, Default)
Use `run_workflow` for deterministic fan-out across beats, sources, or QC checks. Always use `model="flash"` for bounded gathering/drafting and wrap with `with_budget(...)`.

```python
phase("Beat Research & Asset Discovery")
beats = [
    {"id": "act1", "topic": "Opening hook facts and primary sources"},
    {"id": "act2", "topic": "Core chronology and verified dates"},
    {"id": "act3", "topic": "Resolution, aftermath, and citations"},
]

async def run_fanout(scope):
    return await parallel(
        beats,
        lambda b: agent(
            f"Research beat {b['id']}: {b['topic']}. Return ONLY verified facts, direct URLs, dates, and candidate archive leads. Mark uncertain items UNVERIFIED.",
            schema={
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "facts": {"type": "array", "items": {"type": "string"}},
                    "sources": {"type": "array", "items": {"type": "string"}},
                    "asset_leads": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["id", "facts", "sources"],
            },
            role=f"Research {b['id']}",
            type_name="research",
            model="flash",
        ),
    )

results = await with_budget(run_fanout, max_tokens=250_000, max_agents=6, max_seconds=300)
for r in results:
    log(r["id"], f"{len(r['facts'])} facts", f"{len(r['sources'])} sources")
```

### Option B: `/swarm` (User-Invoked Parallel Streams)
Use `/swarm` **only when explicitly invoked by the user**. Split work by **disjoint subfolder ownership** so workers never overwrite each other:

| Worker Role | Owned Path(s) | Deliverable |
|---|---|---|
| `researcher` | `<project>/research_dossier.md`, `<project>/credits.md` | Verified source ledger + rights table |
| `blender-acts` | `<project>/blend/`, `<project>/scripts/02_*` | 3D scenes & rendered plates |
| `hf-motion` | `<project>/hf_project/`, `<project>/snapshots/` | HyperFrames timelines, maps, titles |
| `packaging-shorts` | `<project>/youtube_packaging.md`, `<project>/out/shorts_plan.md` | Titles, thumbnail briefs, chapters, Shorts cuts |

## Phase 3 — Pre-Launch Handoff Checklist
- [ ] `<project>/brief.md` and `<project>/timing.json` exist on disk.
- [ ] Every worker has explicit, non-overlapping file ownership.
- [ ] Bulk asset screening (15+ candidates) is routed through `.agents/skills/multimodal-triage` first.
- [ ] Final master integration triggers `.agents/skills/studio-multimodal-qa` before sign-off.
