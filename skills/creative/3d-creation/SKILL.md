---
name: 3d-creation
description: >-
  当交付交互式 3D 网页、滚动叙事或 WebGL 视觉体验，或明确要求通过 Blender MCP 在实时视口从零搭建物体、场景或特效时使用，不因仅提及 Blender、建模或 Three.js 触发。
---

# 3D Creation

## Choose the workflow by the requested result

Use this skill for interactive 3D web experiences or for building objects, scenes and effects in a live Blender session. A mention of Blender, modeling or Three.js alone does not select it. Do not automatically select it for a standalone offline asset, final still or film. When explicitly invoked for an offline build, use the Blender reference below.

| Requested result | Read before starting | Verification |
|---|---|---|
| Interactive 3D page, scroll narrative, product viewer or shader demo | `references/narrative-website.md`, then `references/design-principles.md` | Test interactions and inspect browser screenshots. No Blender MCP is needed for the web workflow. |
| Build from scratch in a specified Blender viewport via MCP | `references/blender-modeling.md` | Confirm access to the intended scene and inspect actual viewport captures or renders. |

For a mixed request, read all three references. Either workflow can run independently. If the model is missing, continue independent web work and label any placeholder. Verify the integrated result with the real asset before claiming completion.

## When Blender MCP is unavailable

- Check the connection and the target scene before live edits. If the user requires MCP or a specific live session, report the blocker and pause only the live operations. A separate file cannot satisfy a live edit.
- If the task permits offline execution, verify a local Blender runtime and follow the headless steps in `references/blender-modeling.md`. Identify the result as offline output.
- If neither route works, continue independent work such as planning or website development. Mark unexecuted scripts, missing files and unverified visuals explicitly. Never claim an unobserved scene change.

## Visual verification for executed work

**These outputs almost never come out right on the first try, and you cannot judge them from code alone.** You must render/screenshot the actual result, inspect it visually with your image-understanding capability, diff it against the spec, fix, and look again. Budget multiple iterations from the start:

- Blender modeling: at least 3 iterations; complex tasks at least 5.
- Websites: hero screen typically 3–5 rounds; a full page 8–15 rounds is normal.

"The agent said it did X" but the render/screenshot doesn't show it is dishonest design. A report ≠ the actual thing. "No console errors, resources 200" is the floor, not the finish line.
