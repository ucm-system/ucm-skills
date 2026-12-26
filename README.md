# UCM Skills

团队共享的 Agent Skills。每个 Skill 都在 `skills/` 下独立维护，可按需安装。

## review-architecture

[架构级代码检视](skills/review-architecture/SKILL.md) 支持 GitHub PR、本地变更和子系统架构评审。默认用中文交付草稿。安装 Skill 不会创建定时任务，也不会授权在 GitHub 发表评论。

### 在 Codex 中使用

在有仓库读取权限的环境中克隆并复制技能目录。下面的命令会保留已有的同名安装。

```bash
gh repo clone ucm-system/ucm-skills
cd ucm-skills
dest="${CODEX_HOME:-$HOME/.codex}/skills/review-architecture"
if [ -e "$dest" ] || [ -L "$dest" ]; then
    echo "已有同名 Skill，保留 $dest"
else
    mkdir -p "$(dirname "$dest")" && cp -R skills/review-architecture "$dest"
fi
```

在新会话中按需要选择评审范围。

- `使用 $review-architecture 评审这个 PR，先给我看中文草稿。`
- `使用 $review-architecture 巡查 ModelEngine-Group/unified-cache-management 最近 14 天创建的开放 PR。`
- `使用 $review-architecture 检查本地未提交的改动，重点看异步加载失败后谁释放缓存块。`

### GitHub 巡查

[评审指南](skills/review-architecture/references/github-pr.md) 说明了作者过滤、历史去重、问题评分、评论措辞和授权后的回读流程。批量巡查 UCM 主仓时，先跳过 `mag1c-h` 和 `ygwpz` 创建的 PR。指定单个 PR 或评审其他仓库时不应用该作者规则。

[只读采集脚本](skills/review-architecture/scripts/pr_context.py) 使用 Python 3.9+ 标准库和已登录的 GitHub CLI（支持 `gh api --slurp`）。输出包含讨论原文，请按仓库的访问范围保管。脚本只采集元数据和讨论，由评审者结合代码判断是否已评审、是否值得提出意见。

```bash
python3 skills/review-architecture/scripts/pr_context.py --help
python3 -m unittest discover -s tests -v
```
