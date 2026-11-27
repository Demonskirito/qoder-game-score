# Connector 依赖说明

## 结论：本插件无外部 Connector 依赖

`score-director` 的全部工作是**判断氛围、写规格书、用本地 Python 合成音频**。不连接任何外部系统，不需要任何凭证，不联网。

## 逐项说明

| 组件 | 外部连接 | 凭证 | 说明 |
|---|---|---|---|
| `score-director` 技能 | 无 | 无 | 只读写本地 Markdown / JSON |
| `bin/score_mcp.py` | 无 | 无 | Python 标准库合成 WAV，纯本地计算 |
| `bin/hook_remind.py` | 无 | 无 | 只读取 hook 传入的 JSON |
| `music-reviewer` 子代理 | 无 | 无 | 只复核文本 |
| `/score` 命令 | 无 | 无 | 纯本地命令 |

## 明确不做的事

- 不调用付费生图服务（OpenAI 图像、Codex 生图等）。
- 不调用付费生音服务（ElevenLabs、Lyria、Suno 等）。
- 不读取远端音乐库或需要 OAuth 的音频 API。
- 不上传游戏代码、场景描述或规格书到第三方服务。

## 环境要求（非 Connector）

- 需要本机有 **Python 3.8+**，且 `python` 命令在 PATH 中。
- 不需要 pip 安装包，不需要 Hugging Face 账号，不需要 GPU。

## 如果将来要接外部音频服务

按 Qoder 规范，在插件根目录新增声明式 Connector 配置（`{{USER_CONFIG}}` 占位符 + `_setup` 引导），并在 `plugin.json` 声明 `mcpServers`。届时需更新本文件，逐项列出新增依赖、资源、权限与配置方式。当前版本不需要。
