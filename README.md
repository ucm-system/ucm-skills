[English](README.en.md) | **简体中文**

![UCM Skills](assets/hero.svg)

[![CI](https://github.com/ucm-system/ucm-skills/actions/workflows/test.yml/badge.svg)](https://github.com/ucm-system/ucm-skills/actions/workflows/test.yml)
[![MIT](https://img.shields.io/badge/License-MIT-007c73.svg)](LICENSE)

[UCM](https://github.com/ModelEngine-Group/unified-cache-management) 社区的 Agent Skills 集合。在 Codex 或 Claude Code 中按需安装，也适用于其他代码仓库。

## Skills

| Skill | 用途 | 调用示例 |
| --- | --- | --- |
| [review-architecture](skills/review-architecture/SKILL.md) | 评审 PR、本地改动与模块架构 | `$review-architecture 检查加载失败后谁释放缓存块` |

## 安装

在项目目录运行下面的命令，按提示选择 Skill 和客户端。

```bash
npx skills add ucm-system/ucm-skills
```

也可以把 [skills](skills) 下需要的目录复制到客户端的技能目录。新开会话后，直接使用表格中的示例。

## 贡献

在 `skills/<名称>/` 下添加 `SKILL.md`，并在中英文目录表中各补一行，写明用途和一个能直接试用的例子。
