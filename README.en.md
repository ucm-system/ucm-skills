**English** | [简体中文](README.md)

![UCM Skills](assets/hero.svg)

[![CI](https://github.com/ucm-system/ucm-skills/actions/workflows/test.yml/badge.svg)](https://github.com/ucm-system/ucm-skills/actions/workflows/test.yml)
[![MIT](https://img.shields.io/badge/License-MIT-007c73.svg)](LICENSE)

Agent skills from the [UCM](https://github.com/ModelEngine-Group/unified-cache-management) community for use in any project with Codex or Claude Code.

## Skills

| Skill | Purpose | Example |
| --- | --- | --- |
| [review-architecture](skills/review-architecture/SKILL.md) | Review PRs, code and design | `$review-architecture Review PR #123 in English` |

## Install

Run this in your project and choose the skills and client you want.

```bash
npx skills add ucm-system/ucm-skills
```

You can also copy a folder from [skills](skills) into your client's skills directory. Start a new session and try an example from the table.

## Contribute

Add `skills/<name>/SKILL.md` and a row to both language versions of the catalog. Include a short description and a prompt someone can try.
