# Blender 3D Modeling / VFX Workflow

Build a 3D scene from scratch to match the requested geometry, materials, placement and component decomposition. Choose the execution route allowed by the request.

- **Live session.** Verify the intended scene via Blender MCP. Use `execute_blender_code` in small steps and inspect captures or renders from that session. If the connection drops, check the scene state before retrying.
- **Offline build.** When a separate file is acceptable, check `blender --version` and run a self-contained script in a fresh output directory. For example, use `blender --background --factory-startup --python-exit-code 1 --python build.py`. Have the script save a new `.blend` and render review images to explicit output paths. Check the exit status, reopen the saved file in a separate Blender process, and inspect the rendered views. Report only verified outputs and list any pending checks.

Never replace a required MCP connection or live session with an offline build. If execution is blocked, report the missing capability and keep working on independent parts.

Unless the user has different requirements, obey the following:

1. Model with **basic primitives + modifiers** (cube / cylinder / sphere / bevel / subsurf / boolean, etc.). **Do not** rely on importing external assets.
2. **Separable parts** mentioned in the description should be **independent mesh objects** (e.g. "pot body + lid" must be 2 separate objects).
3. Add high-quality materials (matching the colors / textures described). Program-generated textures are encouraged.
4. Add the required effects, including animations, shaders, visual effects, particle systems, and physical simulation.

## Render-inspect-fix loop (mandatory)

You must proactively render and inspect your modeling output. Each render must show the object in its entirety, and rendering from multiple angles is encouraged. Identify and fix issues including:

- Modeling defects (intersecting geometry, floating parts)
- Overly simplistic materials or textures
- Oversimplified geometry
- Structures or proportions that don't match real-world objects

For animation generation, take multiple frames to examine the motion.

Make full use of your image-understanding capability and world knowledge to inspect rendered images for problems. A modeling task generally requires **at least three iterations**; complex tasks require **at least five**.

## Suggested pacing for live MCP calls

- First 1–2 `execute_blender_code` calls: **rough out** the overall shapes.
- Next 2–3 calls: **add detail + materials**.
- Aim to make each code block self-contained and idempotent (safe to re-run).
