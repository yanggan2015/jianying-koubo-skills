# 剪映口播成片项目

本仓库包含可移植的 Cursor Skill：**jianying-koubo-video**。

## 快速开始

1. 阅读并完成：[`.cursor/skills/jianying-koubo-video/SETUP.md`](.cursor/skills/jianying-koubo-video/SETUP.md)
2. 自检：

```powershell
python .cursor\skills\jianying-koubo-video\scripts\setup_check.py
```

3. 生成（默认竖屏 1080×1920，音色「曼波讲故事」）：

```powershell
python .cursor\skills\jianying-koubo-video\scripts\generate_koubo.py `
  --script .cursor\skills\jianying-koubo-video\examples\sample_script.txt `
  --style meme `
  --voice manbo `
  --stock-dir assets\stock `
  --out output\demo.mp4 `
  --draft-name "口播成片Demo"
```

## 可调参数

| 参数 | 默认 | 含义 |
| --- | --- | --- |
| `--style` | `meme` | 画质风格：meme / cinematic / clean / kinetic / draft_only |
| `--voice` | `manbo` | 曼波讲故事；也可 `沉稳解说`、`yunxi` 等 |
| `--width --height` | `1080 1920` | 画面比例 |
| `--stock-dir` | 无 | 本地素材目录，提升画面质量 |

在 Cursor 里直接说：「用剪映口播 skill，曼波音色，电影感风格，生成这段文案的视频」。
