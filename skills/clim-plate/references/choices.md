# Four decisions during a run

An explicit instruction or a saved task/style value counts as a decision. Skip that step and continue. When a choice changes the calculation or requested output, offer two or three relevant options with the recommended option first. Use the host's selectable UI when it is available. Otherwise, offer the same options in short text.

| When | Options to offer | Result |
| --- | --- | --- |
| The local runtime check fails | Set up the isolated Conda environment, select a different Python, or save a task for local execution | Reuse the interpreter that passes the preflight. Set up only after the user chooses to do so |
| Research inputs are ambiguous or incompatible | Confirm the boundary, supply the required data, or use an explicitly different supported indicator | Save the resolved method, data frequency, years and area in the task. Geographic or scientific ambiguity blocks the affected result |
| Map layout is open | Overview with location inset, overview with a location inset and detail, or individual years | Save the chosen layout in the style and output mode. Use `preview` before final exports when requested |
| Final delivery is open | Export the chosen maps, revise the style, or add data-backed interpretation | Repaint from the existing manifest for style changes. Interpretation is optional |

Run a complete request directly. Inspect local files and runtime before asking. A user asking for Rx5d with only monthly precipitation must choose between supplying daily data and changing the indicator. A user who provides daily data, a unique boundary, a style and a delivery format can run without decisions.

The entire skill folder can move to another project or supported Agent. Its scripts, registry and styles are relative to the skill folder. Input paths in a task are resolved relative to that task. Calculations and map exports can run from the terminal without an Agent; keep arrays and raster processing local.
