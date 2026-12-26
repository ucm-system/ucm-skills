# UCM Skills

[English](#english) · [评审指南](skills/review-architecture/references/github-pr.md) · [MIT](LICENSE)

面向代码评审的 Agent Skills。当前提供 [`review-architecture`](skills/review-architecture/SKILL.md)，适用于 UCM 和其他 GitHub 仓库，也能直接检视本地改动。

评审从一个可核对的例子出发，沿调用链判断改动的后果。比如有人把内存页分配改成「每组向上取整」，一条评审意见可以这样写。

> 假设还剩 2 页，准备分给 3 个组。向上取整后每组都会申请 1 页，第三组会失败，前两组拿走的页也不会退回。这里可以继续用原来的 `split_evenly`，按优先级分成 `[1, 1, 0]`，正好用完 2 页。

## 快速开始

将整个 [技能目录](skills/review-architecture) 放入客户端的技能目录即可。以下命令适用于使用 Bash 或 Zsh 的 Codex 用户，会保留已有的同名安装。

```bash
git clone https://github.com/ucm-system/ucm-skills.git && (
    cd ucm-skills || exit 1
    dest="${CODEX_HOME:-$HOME/.codex}/skills/review-architecture"
    if [ -e "$dest" ] || [ -L "$dest" ]; then
        echo "Already installed: $dest"
    else
        mkdir -p "$(dirname "$dest")" && cp -R skills/review-architecture "$dest"
    fi
)
```

在新会话里试一条指令。

| 场景 | 示例 |
| --- | --- |
| 本地改动 | `使用 $review-architecture 检查未提交的修改，重点看异步加载失败后谁释放缓存块。` |
| 单个 PR | `使用 $review-architecture 评审当前仓库的 PR #123，先给我看草稿。` |
| 批量巡查 | `使用 $review-architecture 巡查当前仓库最近 14 天创建的开放 PR，跳过 build-bot。` |
| 架构分析 | `使用 $review-architecture 追踪一次缓存写入，找出重复维护的状态和出错后的清理路径。` |

**默认只在聊天里给出草稿。** 安装不会创建定时任务。只有用户明确授权，评审助手才会向 GitHub 发表评论。单个 PR 最多一条实质性意见，提交前会复核最新代码和讨论。

## GitHub 评审如何去重

批量巡查按创建时间分页，默认覆盖最近 14 天仍开放的 PR，不预设作者名单。评审助手核对当前账号的 review、行内评论和 PR 对话。自己已批准、请求修改或提过实质性意见的 PR 会整单跳过。其他人讨论过同一根因时，继续检查独立问题。

可选的[只读脚本](skills/review-architecture/scripts/pr_context.py) 负责采集账号、PR 元数据和讨论。判断意见是否重复、核对代码和起草评论由评审助手完成。脚本使用 Python 3.9+ 标准库及已登录 github.com 的 GitHub CLI，需要支持 `gh api --slurp`。本地代码评审无需 GitHub 账号。

在仓库根目录运行，替换仓库名、PR 编号或要排除的登录名。

```bash
python3 skills/review-architecture/scripts/pr_context.py OWNER/REPO 123
python3 skills/review-architecture/scripts/pr_context.py OWNER/REPO --exclude-author build-bot
```

脚本向标准输出写入 JSON Lines，包含 PR 正文和讨论原文。请勿把私有仓库的采集结果提交到公开仓库。输出字段、部分读取失败时的处理和发表条件见[评审指南](skills/review-architecture/references/github-pr.md)。

## 参与贡献

欢迎用最小示例说明误报、漏报或安装问题。修改采集逻辑时，请补充离线用例。测试使用模拟数据，不需要 GitHub 令牌。

```bash
python3 -m unittest discover -s tests -v
```

## English

[review-architecture](skills/review-architecture/SKILL.md) reviews local changes, GitHub pull requests, and subsystem architecture. Use the [installation snippet](#快速开始) above or copy the skill directory into your client's skills folder. Start a new session and try this prompt.

> Use $review-architecture to review my uncommitted changes. Trace the error path and draft the findings in English.

Reviews default to Chinese. The skill drafts at most one substantive comment per PR and requires explicit authorization to post. The optional [GitHub helper](skills/review-architecture/scripts/pr_context.py) only reads data. Run it with Python 3.9+ and an authenticated GitHub CLI supporting `gh api --slurp`. No GitHub access is needed to review local changes.
