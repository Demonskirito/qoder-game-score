---
description: 为当前游戏场景定氛围、出规格书、本地合成并生成试听页
argumentHint: <场景描述，如"竹林探索，躲避野猪">
---

# /score · 配乐导演

调用 `score-director` 技能，把下面的场景变成可试听的配乐。

**用户给的场景：** $ARGUMENTS

## 执行步骤

1. 若场景为空，先问用户：这是哪个游戏、什么场景、玩家此刻处境？不要脑补。
2. 先调 `read_game_context` 了解游戏项目结构（有 `game_dir` 时）。
3. 按 `references/atmosphere-spec.md` 定五维判断，每项写依据；输出分层计划表。
4. 按 `references/spec-json.md` 把决策转成 JSON，存到 `assets/audio/spec-<场景>.json`。
5. 调 `render_layers` 合成（本地、零成本），输出到 `assets/audio/out-<场景>/`。
6. 调 `build_audition_page` 生成试听页，输出 `assets/audio/audition-<场景>.html`。
7. 告诉用户试听页路径，请他选 A/B/C。**你听不见，必须等人拍板。**
8. 人选定后：调 `apply_to_game` 写 manifest，再调 `snapshot` 存快照。
9. 最后用一句大白话总结：为什么是这个氛围。

## 约束

- 全程零成本：只用本地 MCP 合成，不调用任何付费生图或生音服务。
- 不擅自替换游戏正在播的音乐；人没试听确认前不写 manifest。
- 不输出"来点紧张的音乐"这种自由文本，必须落成结构化规格书。
- 需要第二意见时，委托 `music-reviewer` 子代理复核规格书。
