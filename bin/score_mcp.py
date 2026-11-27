#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""score-director MCP server (stdio, zero dependency).

Provides local, cost-free layered music synthesis driven by an atmosphere spec.
Speaks MCP over newline-delimited JSON-RPC 2.0 on stdin/stdout.
All logs go to stderr so stdout stays clean for protocol messages.
"""

import json
import math
import random
import struct
import sys
import wave
from array import array
from datetime import datetime
from pathlib import Path

PROTOCOL = "2024-11-05"
SR = 22050
FADE_SECONDS = 0.05
CANDIDATES = ("A", "B", "C")


def log(msg):
    print("[score-director] " + str(msg), file=sys.stderr, flush=True)


# ---------------------------------------------------------------- tool schemas

TOOLS = [
    {
        "name": "read_game_context",
        "description": (
            "读取游戏项目结构，找出场景名与已有音频目录。用于配乐决策前了解情境。"
            "不改变任何文件。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "game_dir": {"type": "string", "description": "游戏项目根目录"},
            },
            "required": ["game_dir"],
        },
    },
    {
        "name": "render_layers",
        "description": (
            "按氛围规格书 JSON 本地合成分层 WAV：每层一个文件、一份总混音、"
            "以及 A/B/C 三个候选变体。零 API key、零费用。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec_path": {"type": "string", "description": "规格书 JSON 文件路径"},
                "output_dir": {"type": "string", "description": "音频输出目录"},
            },
            "required": ["spec_path", "output_dir"],
        },
    },
    {
        "name": "build_audition_page",
        "description": (
            "生成编号试听 HTML 页面（A/B/C 候选 + 各分层），供人用耳朵拍板。"
            "因为 agent 听不见，此步骤不可跳过。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "audio_dir": {"type": "string", "description": "render_layers 的输出目录"},
                "output_path": {"type": "string", "description": "试听页 HTML 输出路径"},
            },
            "required": ["audio_dir", "output_path"],
        },
    },
    {
        "name": "apply_to_game",
        "description": (
            "把选定的氛围与分层映射写入游戏项目的 audio-manifest.json。"
            "只写 manifest，不修改游戏代码，不替换正在播放的音乐。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "game_dir": {"type": "string", "description": "游戏项目根目录"},
                "spec_path": {"type": "string", "description": "规格书 JSON 文件路径"},
                "audio_dir": {"type": "string", "description": "音频输出目录（相对 game_dir 或绝对）"},
                "chosen": {"type": "string", "description": "人试听后选中的候选编号 A/B/C"},
            },
            "required": ["game_dir", "spec_path", "audio_dir", "chosen"],
        },
    },
    {
        "name": "snapshot",
        "description": "保存当前音频配置的版本快照，便于改坏后回退。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "game_dir": {"type": "string", "description": "游戏项目根目录"},
                "label": {"type": "string", "description": "快照标签"},
            },
            "required": ["game_dir"],
        },
    },
    {
        "name": "rollback",
        "description": "从快照恢复 audio-manifest.json。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "game_dir": {"type": "string", "description": "游戏项目根目录"},
                "snapshot_id": {"type": "string", "description": "快照 ID"},
            },
            "required": ["game_dir", "snapshot_id"],
        },
    },
]


# ------------------------------------------------------------------- synthesis

def note_freq(midi):
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def osc(wave, phase_cycles, t):
    p = phase_cycles % 1.0
    if wave == "sine":
        return math.sin(2.0 * math.pi * p)
    if wave == "triangle":
        return (2.0 / math.pi) * math.asin(math.sin(2.0 * math.pi * p))
    if wave == "square":
        return 1.0 if p < 0.5 else -1.0
    if wave == "saw":
        return 2.0 * p - 1.0
    if wave == "noise":
        return random.uniform(-1.0, 1.0)
    return math.sin(2.0 * math.pi * p)


def envelope(local, attack=0.08, release=0.15):
    """Simple AD envelope per note; prevents clicks on note boundaries."""
    if local < attack:
        return local / attack
    if local > 1.0 - release:
        return (1.0 - local) / release
    return 1.0


def render_layer_samples(layer, total_sec, bpm, transpose=0, seed=0):
    random.seed(seed)
    n = int(total_sec * SR)
    buf = array("f", [0.0]) * n
    wave_type = layer.get("wave", "sine")
    gain = float(layer.get("gain", 0.25))
    notes = layer.get("notes", [])
    beat_sec = 60.0 / bpm
    beats = float(layer.get("beats", 1))
    note_sec = beat_sec * beats if notes else total_sec
    note_len = max(1, int(note_sec * SR))

    for i in range(n):
        local = (i % note_len) / note_len
        if notes:
            midi = notes[(i // note_len) % len(notes)] + transpose
            phase = (i % note_len) * note_freq(midi) / SR
        else:
            phase = i * 110.0 / SR if wave_type != "noise" else 0.0
        buf[i] = osc(wave_type, phase, i / SR) * envelope(local) * gain

    fade = min(int(FADE_SECONDS * SR), n // 2)
    for i in range(fade):
        k = i / fade
        buf[i] *= k
        buf[n - 1 - i] *= k
    return buf


def mix_samples(layers_bufs):
    n = max(len(b) for b in layers_bufs) if layers_bufs else 0
    out = array("f", [0.0]) * n
    for b in layers_bufs:
        for i, v in enumerate(b):
            out[i] += v
    peak = max((abs(v) for v in out), default=1.0)
    if peak > 0.95:
        scale = 0.95 / peak
        for i in range(n):
            out[i] *= scale
    return out


def write_wav(path, samples):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        frames = bytearray()
        for s in samples:
            v = int(max(-1.0, min(1.0, s)) * 32767.0)
            frames.extend(struct.pack("<h", v))
        w.writeframes(bytes(frames))


def load_spec(path):
    p = Path(path)
    if not p.exists():
        raise ValueError("规格书不存在: " + str(p))
    data = json.loads(p.read_text(encoding="utf-8"))
    if "layers" not in data or not isinstance(data["layers"], list):
        raise ValueError("规格书缺少 layers 数组")
    data.setdefault("bpm", 90)
    data.setdefault("bars", 8)
    data.setdefault("scene_id", "scene")
    return data


# ------------------------------------------------------------------- tool impls

def tool_read_game_context(args):
    root = Path(args["game_dir"])
    if not root.exists():
        raise ValueError("游戏目录不存在: " + str(root))
    files = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and "node_modules" not in p.parts and ".git" not in p.parts:
            files.append(str(p.relative_to(root)))
    candidates = [f for f in files if f.lower().endswith((".json", ".js", ".ts", ".html"))]
    result = {
        "game_dir": str(root),
        "file_count": len(files),
        "key_files": candidates[:60],
        "has_game_json": (root / "game.json").exists(),
        "audio_dir_exists": (root / "assets" / "audio").exists(),
        "hint": "把场景名、玩法、世界观写进氛围规格书的身份卡，再定五维。",
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


def tool_render_layers(args):
    spec = load_spec(args["spec_path"])
    out = Path(args["output_dir"])
    out.mkdir(parents=True, exist_ok=True)
    total_sec = float(spec["bars"]) * 4.0 * 60.0 / float(spec["bpm"])
    bpm = float(spec["bpm"])

    layers_dir = out / "layers"
    layers_dir.mkdir(exist_ok=True)
    per_layer = []
    for idx, layer in enumerate(spec["layers"]):
        name = layer.get("name", "layer" + str(idx))
        buf = render_layer_samples(layer, total_sec, bpm, seed=idx + 1)
        target = layers_dir / (name + ".wav")
        write_wav(target, buf)
        per_layer.append({
            "name": name,
            "file": str(target),
            "trigger": layer.get("trigger", "always"),
            "gain": layer.get("gain", 0.25),
        })

    base_bufs = [render_layer_samples(l, total_sec, bpm, seed=i + 1)
                 for i, l in enumerate(spec["layers"])]
    write_wav(out / "mix.wav", mix_samples(base_bufs))

    cand_dir = out / "candidates"
    cand_dir.mkdir(exist_ok=True)
    for ci, label in enumerate(CANDIDATES):
        transpose = (0, 2, -2)[ci]
        seed = 100 + ci
        bufs = [render_layer_samples(l, total_sec, bpm, transpose=transpose, seed=seed + i)
                for i, l in enumerate(spec["layers"])]
        write_wav(cand_dir / (label + ".wav"), mix_samples(bufs))

    manifest = {
        "scene_id": spec["scene_id"],
        "bpm": spec["bpm"],
        "bars": spec["bars"],
        "duration_seconds": round(total_sec, 2),
        "sample_rate": SR,
        "layers": per_layer,
        "mix": str(out / "mix.wav"),
        "candidates": [str(cand_dir / (c + ".wav")) for c in CANDIDATES],
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }
    (out / "render-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return json.dumps(manifest, ensure_ascii=False, indent=2)


def tool_build_audition_page(args):
    audio_dir = Path(args["audio_dir"])
    output = Path(args["output_path"])
    output.parent.mkdir(parents=True, exist_ok=True)
    render_m = audio_dir / "render-manifest.json"
    if not render_m.exists():
        raise ValueError("找不到 render-manifest.json，请先调用 render_layers")
    data = json.loads(render_m.read_text(encoding="utf-8"))

    cand_rows = []
    for label, wav_path in zip(CANDIDATES, data.get("candidates", [])):
        rel = Path(wav_path).relative_to(output.parent) if output.parent in Path(wav_path).parents else wav_path
        cand_rows.append(
            '<div class="card"><h3>候选 ' + label + '</h3>'
            '<audio controls preload="none" src="' + str(rel).replace("\\", "/") + '"></audio>'
            '<p>变体 ' + str(CANDIDATES.index(label) + 1) + '：调性偏移与随机种子不同。</p></div>'
        )
    layer_rows = []
    for layer in data.get("layers", []):
        rel = Path(layer["file"]).relative_to(output.parent) if output.parent in Path(layer["file"]).parents else layer["file"]
        layer_rows.append(
            '<div class="card"><h3>层：' + layer["name"] + '</h3>'
            '<audio controls preload="none" src="' + str(rel).replace("\\", "/") + '"></audio>'
            '<p>触发：' + layer.get("trigger", "always") + '　增益：' + str(layer.get("gain")) + '</p></div>'
        )

    html = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>配乐试听 - {scene}</title><style>
body{{font-family:system-ui,sans-serif;max-width:900px;margin:32px auto;padding:0 16px;color:#222}}
h1{{font-size:20px}} h3{{font-size:15px;margin:0 0 8px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}}
.card{{border:1px solid #ddd;border-radius:10px;padding:14px}}
audio{{width:100%}} p{{font-size:13px;color:#666}}
.note{{background:#fff8e6;border-left:4px solid #e0a800;padding:10px 14px;font-size:14px}}
</style></head><body>
<h1>配乐试听 · {scene}</h1>
<div class="note">agent 听不见声音。请逐个试听 A / B / C，选出最贴合场景的一个，
再把编号告诉 agent（它会写入 audio-manifest.json）。</div>
<h2>候选变体</h2><div class="grid">{cands}</div>
<h2>分层</h2><div class="grid">{layers}</div>
</body></html>""".format(
        scene=data.get("scene_id", "scene"),
        cands="".join(cand_rows),
        layers="".join(layer_rows),
    )
    output.write_text(html, encoding="utf-8")
    return json.dumps({"audition_page": str(output), "candidates": list(CANDIDATES)},
                      ensure_ascii=False, indent=2)


def tool_apply_to_game(args):
    root = Path(args["game_dir"])
    spec = load_spec(args["spec_path"])
    chosen = args["chosen"].strip().upper()
    if chosen not in CANDIDATES:
        raise ValueError("chosen 必须是 A / B / C 之一")
    audio_dir = Path(args["audio_dir"])
    if not audio_dir.is_absolute():
        audio_dir = (root / audio_dir).resolve()

    manifest = {
        "scene_id": spec["scene_id"],
        "bpm": spec["bpm"],
        "chosen": chosen,
        "audio_file": str(audio_dir / "candidates" / (chosen + ".wav")),
        "layers_dir": str(audio_dir / "layers"),
        "triggers": {
            l.get("name", "layer" + str(i)): l.get("trigger", "always")
            for i, l in enumerate(spec["layers"])
        },
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    target = root / "audio-manifest.json"
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return json.dumps({"manifest": str(target), "chosen": chosen,
                       "note": "只写 manifest，未修改游戏代码；请自行在游戏里读取该文件接入播放。"},
                      ensure_ascii=False, indent=2)


def tool_snapshot(args):
    root = Path(args["game_dir"])
    src = root / "audio-manifest.json"
    if not src.exists():
        raise ValueError("找不到 audio-manifest.json，先 apply_to_game")
    label = args.get("label", "auto")
    snaps = root / ".score-snapshots"
    snaps.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    sid = stamp + "-" + label
    dst = snaps / (sid + ".json")
    dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    return json.dumps({"snapshot_id": sid, "file": str(dst)}, ensure_ascii=False, indent=2)


def tool_rollback(args):
    root = Path(args["game_dir"])
    src = root / ".score-snapshots" / (args["snapshot_id"] + ".json")
    if not src.exists():
        raise ValueError("快照不存在: " + str(src))
    dst = root / "audio-manifest.json"
    dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    return json.dumps({"restored": str(dst), "from": str(src)}, ensure_ascii=False, indent=2)


TOOL_IMPL = {
    "read_game_context": tool_read_game_context,
    "render_layers": tool_render_layers,
    "build_audition_page": tool_build_audition_page,
    "apply_to_game": tool_apply_to_game,
    "snapshot": tool_snapshot,
    "rollback": tool_rollback,
}


# ------------------------------------------------------------------ MCP dispatch

def dispatch(msg):
    method = msg.get("method")
    mid = msg.get("id")
    params = msg.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0", "id": mid,
            "result": {
                "protocolVersion": PROTOCOL,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "score-director", "version": "0.2.0"},
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        impl = TOOL_IMPL.get(name)
        if impl is None:
            return {"jsonrpc": "2.0", "id": mid,
                    "error": {"code": -32601, "message": "Unknown tool: " + str(name)}}
        try:
            text = impl(params.get("arguments") or {})
            return {"jsonrpc": "2.0", "id": mid,
                    "result": {"content": [{"type": "text", "text": text}]}}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": mid,
                    "result": {"content": [{"type": "text", "text": "ERROR: " + str(exc)}],
                               "isError": True}}
    if mid is not None:
        return {"jsonrpc": "2.0", "id": mid,
                "error": {"code": -32601, "message": "Unknown method: " + str(method)}}
    return None


def main():
    log("MCP server ready (stdio)")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception as exc:
            log("invalid JSON: " + str(exc))
            continue
        resp = dispatch(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
