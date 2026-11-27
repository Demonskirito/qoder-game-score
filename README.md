# game-score-director · 游戏配乐导演插件

[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://www.python.org/)
[![Qoder Plugin](https://img.shields.io/badge/Qoder-plugin-purple.svg)](https://www.qoder.com/)

一个 **Qoder 插件级包**：你和 agent 聊「这一段该配什么氛围的音乐」，它输出结构化的氛围规格书，再由本地零依赖 MCP 服务合成分层音乐，生成 A/B/C 试听页让你用耳朵拍板。

> **核心理念**：你不是作曲家，你是导演。产物是一张能让程序照着执行的「氛围规格书」。

包含 Skill（决策层）、MCP Server（执行层）、Subagent（复核层）、斜杠命令、PostToolUse 钩子与版本快照回退。

## 它能做什么

1. 你说「这一段该配什么音乐」，它先问清游戏类型、场景、玩家处境。
2. 输出五维判断（mood / genre / energy / atmosphere / intent）+ 判断依据。
3. 生成分层规格（铺底 / 氛围 / 低音 / 鼓点 / 旋律 / 点缀），标明进出条件。
4. **本地合成**分层 WAV + A/B/C 三个候选变体（Python 标准库，无需联网、无需 API key）。
5. **生成试听页**：因为 agent 听不见，让你用耳朵拍板选 A/B/C。
6. 写入 `audio-manifest.json`，存快照，改坏了可回退。
7. 可委托 `music-reviewer` 子代理做第二意见复核。

## 快速开始

### 1. 克隆仓库

```bash
git clone https://github.com/<owner>/game-score-director.git
cd game-score-director
```

把 `<owner>` 换成你的 GitHub 用户名或组织名。

### 2. 安装到 Qoder

**方式 A · 命令行安装目录**

```bash
# Git Bash / macOS / Linux
qoder plugins install "$(pwd)"
```

```powershell
# Windows PowerShell
qoder plugins install (Get-Location).Path
```

**方式 B · 打成 zip 后在插件面板导入**

```bash
python scripts/package.py
```

生成的 `game-score-director-<version>.zip` 符合 Qoder「zip 根目录即插件根目录」的要求，可直接导入。版本号从 `.qoder-plugin/plugin.json` 读取，无需手动改。

### 3. 重载插件

重启 CLI，或执行 `/plugins reload`（IDE 内用 `/skills reload`）。

### 4. 试一下

```
/score 竹林探索场景，玩家在收集竹笋、躲避野猪
```

也可以直接用自然语言问：「Boss 战要什么氛围的音乐？」插件会根据 `SKILL.md` 的 description 自动判断是否调用。

## 环境要求

- **Python 3.8+**，仅用于 MCP 合成服务。Windows 上确保 `python` 在 PATH 中。
- 不需要 pip 安装任何包，不需要 API key，不需要联网。
- MCP 配置使用 `${QODER_PLUGIN_ROOT}` 指向插件根目录。如果 Qoder 不展开该变量，把 `mcp.json` 里的 `args[0]` 改成 `bin/score_mcp.py` 的绝对路径。

## 目录结构

```
game-score-director/
├── .qoder-plugin/
│   └── plugin.json              # 插件清单（name/version/components）
├── skills/
│   └── score-director/
│       ├── SKILL.md             # 配乐导演技能（决策层）
│       └── references/
│           ├── atmosphere-spec.md   # 给人看的规格书模板 + 示例
│           └── spec-json.md         # 给机器看的 JSON 输入契约
├── agents/
│   └── music-reviewer.md        # 规格书复核子代理
├── commands/
│   └── score.md                 # /score 斜杠命令
├── bin/
│   ├── score_mcp.py             # 零依赖 MCP 合成服务（6 个工具）
│   └── hook_remind.py           # 改动后提醒快照的钩子脚本
├── hooks/
│   └── hooks.json               # PostToolUse 钩子
├── scripts/
│   └── package.py               # 重新打包成可导入 zip
├── mcp.json                     # MCP server 声明
├── qoder.md                     # 项目指令（角色与护栏）
├── CONNECTORS.md                # 外部依赖说明（无）
├── LICENSE                      # MIT
└── README.md
```

## 插件级组件清单

| 组件 | 文件 | 作用 |
|---|---|---|
| Skill | `skills/score-director/` | 决策层：定氛围、写规格书 |
| MCP Server | `bin/score_mcp.py` + `mcp.json` | 执行层：6 个真实工具，本地合成 WAV |
| Subagent | `agents/music-reviewer.md` | 复核层：六项清单挑刺 |
| Command | `commands/score.md` | 手动触发完整链路 |
| Hook | `hooks/hooks.json` + `bin/hook_remind.py` | 改动配乐配置后提醒存快照 |
| Project instruction | `qoder.md` | 角色人设与六条护栏 |

## 工作原理

```
read_game_context → 写规格书 JSON → render_layers → build_audition_page
→ 人试听选 A/B/C → apply_to_game → snapshot
```

六个 MCP 工具：`read_game_context`、`render_layers`、`build_audition_page`、`apply_to_game`、`snapshot`、`rollback`。试听页是本地 HTML，浏览器打开即可播放 WAV 候选。选定后写入 `audio-manifest.json`，游戏代码读取该文件接入播放。

## 当前边界

- 合成器用的是基础振荡器（sine / triangle / square / saw / noise）+ AD 包络 + 循环淡入淡出，音质是**原型级**，不是母带级。适合定氛围、做原型，不适合直接当发行版配乐。
- `apply_to_game` 只写 `audio-manifest.json`，**不修改游戏代码**。游戏侧读取 manifest 并播放是接入方的活。
- A/B/C 候选是调性偏移 ±2 半音 + 不同随机种子，不是三种完全不同的风格。
- 零外部依赖：无 Connector、无凭证、无联网音频服务。详见 [CONNECTORS.md](CONNECTORS.md)。
- 未在本项目内实测 Qoder 的真实导入流程（开发环境无 Qoder CLI）；zip 结构与 JSON 按官方文档编写，实际导入请在你的 Qoder 环境验证一次。

## 设计来源

参考四个渠道的实践：Codex（`codex-game-music-skill` 的分层与场景推断）、Claude（DJ Claude 的 vibes / conductor、Otohiroi 的「agent 听不见 → 编号试听」）、Gemini（Atmos 五维判断）、DSH（`dsh-game-studio` 的模板起步与版本回退）。

## 许可证

MIT，见 [LICENSE](LICENSE)。
