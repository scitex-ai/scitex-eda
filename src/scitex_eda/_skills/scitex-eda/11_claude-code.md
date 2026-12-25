---
description: |
  [TOPIC] Claude Code
  [DETAILS] Install the pages as a skill and run flows in the background.
tags: [scitex-eda-claude-code]
---

# With Claude Code

```bash
scitex-eda skills install ~/.claude/skills      # or <project>/.claude/skills
```

- Start `flow execute` in the background and wait for its exit.
- Judge from `result show` and `result verify`, not from the console text.
- One run folder per run. Several circuits can run at the same time as long as
  the sum of `--jobs` stays below the number of cores.
