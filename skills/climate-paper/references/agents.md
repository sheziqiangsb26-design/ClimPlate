# Install the skill and runtime

Copy the entire `climate-paper` folder to the desired project's skill directory. Open that project in the Agent and authorize workspace and terminal access. GitHub stars have no effect on installation or execution.

| Agent | Project folder | How to test |
| --- | --- | --- |
| Codex | `.agents/skills/climate-paper/` | Ask to use the skill and run its demo. [Codex docs](https://developers.openai.com/codex/skills) |
| Claude Code | `.claude/skills/climate-paper/` | Invoke /climate-paper or mention the skill in the task. [Claude Code docs](https://code.claude.com/docs/en/skills) |
| Gemini CLI | `.gemini/skills/climate-paper/` | Use /skills list and ask for the demo. [Gemini CLI docs](https://geminicli.com/docs/cli/tutorials/skills-getting-started/) |
| Qwen Code | `.qwen/skills/climate-paper/` | List project skills and request the demo. [Qwen Code docs](https://qwenlm.github.io/qwen-code-docs/en/users/features/skills/) |
| Kimi Code CLI | `.agents/skills/climate-paper/` | Open the project and invoke the skill by name. [Kimi Code CLI docs](https://moonshotai.github.io/kimi-code/en/customization/skills) |

Run these commands from the installed `climate-paper` folder. Reuse the same environment for subsequent runs.

```text
conda env create --file scripts/environment.yml
conda run --name climate-paper python -B -X utf8 scripts/demo.py --out demo-run
```

Install [Miniforge](https://github.com/conda-forge/miniforge#install) first if Conda is unavailable. Windows PowerShell also supports `./scripts/setup_environment.ps1`, optionally with `-Conda` to specify its executable. ArcGIS is optional. A working Python 3.11 with compatible packages can run `scripts/check_runtime.py` and the demo directly.

For WorkBuddy, 豆包, or another desktop Agent, import the entire folder where the client supports local skills and verify file and terminal access with the demo. Hosted chat clients can prepare task JSON or interpret an uploaded evidence bundle. Run calculations in an environment that has access to the data and CLI.

The paths follow published documentation. The CLI smoke test and each client's discovery, permissions and invocation are separate checks.
