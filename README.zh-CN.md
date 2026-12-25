# chessvid — 棋局讲解视频工具包

把棋局讲解视频沉淀成三个可复用层级，每层可单独使用，上层复用下层。
核心原则：**棋盘永远程序渲染**（局面与棋谱严格一致），AI 只负责写脚本和配音，
绝不让视频生成模型画棋盘。

![12.Nd5!! 带评估条](docs/assets/nd5-eval.gif)

[English README](README.md) · [架构](docs/ARCHITECTURE.md) ·
[路线图](docs/ROADMAP.md) · [参与贡献](CONTRIBUTING.md) ·
[给 AI Agent 的说明](AGENTS.md)

```
Layer 3  Plan     整局规划：段落编排、连续性校验、时长预算、章节、拼接成片
Layer 2  Segment  带讲解片段：棋盘动画 + 标题/棋谱标记/字幕 + 配音 + 老师形象
Layer 1  Clip     最细粒度：几步棋的 GIF/MP4 动图（无讲解）
Layer 0  Board    棋盘状态与着法解析（UCI/SAN/PGN/FEN，非法着法直接报错）
                  + 逐帧绘图 + Stockfish 评估
```

## 快速开始

依赖：Python ≥ 3.10、ffmpeg、Pillow、python-chess；可选 Stockfish（评估条）、
TTS 后端（配音，无则用 `--silent`）。

```bash
git clone https://github.com/w4lk3r/chessvid.git
cd chessvid
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# Layer 1：从 PGN 截取几步做 GIF
./chessvid.sh clip --pgn examples/rodrigue.pgn --from-ply 22 --to-ply 26 \
  --label "12.Nd5!! exd5 13.exd5+ Ne5" --highlights d5 --arrows c3d5 \
  --eval-bar --out nd5.gif

# Layer 2：单个带讲解片段（默认 16:9 横屏，--layout vertical 输出 1080×1920 竖屏）
./chessvid.sh segment examples/nd5-segment.json --eval-bar --out segment.mp4
./chessvid.sh segment examples/nd5-segment.json --silent --eval-bar --layout vertical --out short.mp4

# Layer 3：校验整局计划，再渲染
./chessvid.sh validate examples/rodrigue-plan.json
./chessvid.sh plan examples/rodrigue-plan.json --eval-bar --out full.mp4
```

## 数据格式要点

- 每段一个想法；`spoken` 给耳朵（坐标念中文，如 d5 念“d 五”，80–110 字 ≈ 18–22 秒），
  `caption` 给眼睛（保留棋谱记号原文），两者分开写，不要合并。
- `moves` 支持 UCI 或 SAN，王车易位写 `O-O`。
- Plan = `meta`（支持 `"layout": "vertical"` 9:16 竖屏或默认 `"horizontal"` 16:9 横屏）+
  `pgn`/`fen` + 有序段落；校验器查非法着法、连续性、配音长度、
  字幕溢出、总时长偏差，渲染产出 MP4 + `timeline.json` + `chapters.txt`。

## 评估条

三层通用 `--eval-bar --eval-depth 18`（或 Plan meta 里 `"eval_bar": true`）。
一支视频内所有局面**同深度**评估（不同深度数字混比是评估条说谎的根源），
条长用 Lichess 胜率公式，按 FEN+深度缓存，将杀显示 M3 / 1-0。

## 查找转折点

`./chessvid.sh analyze examples/rodrigue.pgn` 列出第一局主线中胜率变化最大的五个
回合（按半回合计算）、失误和可能的弃子。用 `--eval-depth` 统一设置搜索深度
（默认 16），用 `--workdir` 指定存放 `eval-cache.json` 的目录（默认当前目录）。

`--json` 输出每个半回合的着法、UCI、着法前后的白方评估、白方胜率变化和走棋方的
胜率损失（单位为百分点）。三个列表中的编号从 1 开始，对应 `plies`。损失至少
10 个百分点算作失误。马、象、车或后走到可以被价值更低的棋子合法吃掉的位置时，
扣除本步吃到的子力后仍可能亏子的着法会被标为弃子候选，是否有意弃子需结合后续判断。

## 配音（TTS）

可插拔：`export CHESSVID_TTS_CMD="my-tts --voice {voice} --out {output}"`，
配音文本从 stdin 传入。没有后端时用 `--silent`。

## 参与贡献

欢迎人类和 AI Agent 一起完善。先读 [AGENTS.md](AGENTS.md)（不变量与 review 清单）
和 [docs/ROADMAP.md](docs/ROADMAP.md)；标 `agent-friendly` 的 issue 是自包含的任务。

```bash
.venv/bin/python tests/test_toolkit.py
```

## 许可证

MIT，见 [LICENSE](LICENSE)。
