# 机器可读规格书 · spec-json.md

> 这是 MCP `render_layers` 的输入契约。Markdown 规格书定完氛围后，必须转成这个 JSON 才能合成。

## 最小示例

```json
{
  "scene_id": "bamboo-explore",
  "bpm": 90,
  "bars": 8,
  "layers": [
    {"name": "base", "wave": "sine", "notes": [57, 60, 64, 60], "beats": 1, "gain": 0.3, "trigger": "always"},
    {"name": "bass", "wave": "triangle", "notes": [33, 36], "beats": 2, "gain": 0.35, "trigger": "threat"},
    {"name": "drums", "wave": "noise", "beats": 1, "gain": 0.15, "trigger": "combat"}
  ]
}
```

保存为 `assets/audio/spec-<场景>.json`，然后把路径传给 `render_layers`。

## 字段说明

### 顶层

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `scene_id` | string | 是 | 场景标识，如 `boss-fight` |
| `bpm` | number | 否 | 速度，默认 90 |
| `bars` | number | 否 | 循环小节数，默认 8。时长 = bars × 4 × 60 / bpm 秒 |
| `layers` | array | 是 | 分层数组，至少一层 |

### 每个 layer

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | string | 是 | 层名，生成 `layers/<name>.wav` |
| `wave` | enum | 否 | `sine` / `triangle` / `square` / `saw` / `noise`，默认 `sine` |
| `notes` | number[] | 否 | MIDI 音高数组，如 `[57, 60, 64]`。省略则生成持续音/噪声 |
| `beats` | number | 否 | 每个音符占几拍，默认 1 |
| `gain` | number | 否 | 增益 0–1，默认 0.25 |
| `trigger` | string | 否 | 进入条件（写进 manifest 供游戏读取），默认 `always` |
| `transpose` | number | 否 | 由合成器在候选变体中自动施加，通常不用填 |

## 波形与氛围的对应（参考，不是死规则）

| 氛围 | 推荐波形 | 音符特征 | 增益建议 |
|---|---|---|---|
| 空旷铺底 | sine / triangle | 长音、稀疏、低音区 | 0.2–0.35 |
| 紧张脉冲 | square / saw | 短促、重复、半音摩擦 | 0.1–0.2 |
| 机械/风声 | noise | 无音符，持续 | 0.05–0.15 |
| 战斗鼓点 | noise | 无音符，beats=0.5 | 0.15–0.25 |
| 旋律点缀 | triangle | 高音区、间隔进入 | 0.1–0.2 |

## 候选变体规则

`render_layers` 自动生成 A/B/C 三个候选：

- **A**：原规格，seed 100
- **B**：整体升 2 个半音，seed 101
- **C**：整体降 2 个半音，seed 102

噪声层因 seed 不同也会有细微差异。人试听后把编号传给 `apply_to_game` 的 `chosen` 参数。

## 输出物

调用 `render_layers` 后，`output_dir` 下会有：

```
output_dir/
├── layers/<name>.wav        每层独立音频
├── mix.wav                  总混音
├── candidates/A.wav B.wav C.wav
└── render-manifest.json     场景/BPM/时长/层/候选清单
```

再调用 `build_audition_page` 生成试听 HTML。工作流细节见 `SKILL.md` 第 4 节。

## 常见错误

- ❌ `notes` 写成音名字符串 `"C4"` → 必须是 MIDI 数字（C4=60）。
- ❌ `gain` 写 100（想表达 100%）→ 必须写 0–1，如 1.0。
- ❌ `layers` 为空 → 合成器会报错。
- ❌ 用 `trigger` 想直接控制播放 → 它只是元数据，真正播放由游戏读取 `audio-manifest.json` 实现。
