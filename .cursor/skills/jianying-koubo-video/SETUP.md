# 换机搭建指南（全新电脑）

目标：拷贝本 skill 后，Agent 执行 `bootstrap_env.py` 即可具备「文案 → 剪映草稿」能力。

## 0. 你需要提前有的（人工 5 分钟）

1. Windows 10/11  
2. 安装 [Python 3.10+](https://www.python.org/downloads/)（勾选 Add to PATH）  
3. 安装 **剪映专业版**（中国区桌面端），打开并**登录一次**  
4. 把本目录放到：

```text
<项目>\.cursor\skills\jianying-koubo-video\
```

或个人 skill：

```text
%USERPROFILE%\.cursor\skills\jianying-koubo-video\
```

## 1. Agent / 你一键执行

在项目根打开终端：

```powershell
python .cursor\skills\jianying-koubo-video\scripts\bootstrap_env.py --project-root .
```

它会自动：

1. 检查 Python ≥ 3.10  
2. 尝试安装 FFmpeg（winget）  
3. 下载并解压 `skills/jianying-editor`（草稿 API / SAMI TTS）  
4. `pip install -r requirements.txt`（本 skill + editor）  
5. 可选安装 Playwright Chromium  
6. 跑 `setup_check.py`

成功标志：终端出现 `Result: all critical checks passed`。

也可：

```powershell
python .cursor\skills\jianying-koubo-video\scripts\agent_run.py --bootstrap
```

## 2. 目录结构（搭建后）

```text
<项目>/
  .cursor/skills/jianying-koubo-video/   ← 本 skill
  skills/jianying-editor/               ← bootstrap 自动安装
  output/                               ← 文案 / MP4 / 中间音频
```

环境变量（可选）：

```powershell
$env:JY_EDITOR_ROOT = "D:\tools\jianying-editor"
$env:JY_SKILL_ROOT = "D:\proj\.cursor\skills\jianying-koubo-video"
```

## 3. 第一条片（验证闭环）

```powershell
python .cursor\skills\jianying-koubo-video\scripts\agent_run.py `
  --script .cursor\skills\jianying-koubo-video\examples\sample_script.txt `
  --draft-name "skill自检成片" `
  --out output\skill_smoke.mp4 `
  --mode both
```

成功标志：

1. `output\skill_smoke.mp4` 可播放  
2. 剪映草稿列表出现 **skill自检成片**（若没有：完全退出剪映再开）

## 4. 日常：提示词 / 文案 → 成片

Agent 按 `SKILL.md`：

1. 提示词 → 写文案 → `score_script.py` ≥ 9  
2. 保存到 `output/script_xxx.txt`  
3. `agent_run.py --script ... --mode both`

只要剪映工程：

```powershell
python ...\agent_run.py --script output\script_xxx.txt --mode draft --draft-name 我的成片
```

## 5. 手动依赖（bootstrap 失败时）

### FFmpeg

```powershell
winget install Gyan.FFmpeg
# 或自行安装后保证 ffmpeg/ffprobe 在 PATH
```

### jianying-editor

```powershell
mkdir skills -Force
# git 可用：
git clone https://github.com/luoluoluo22/jianying-editor-skill.git skills/jianying-editor
# git 不可用：浏览器下载 zip 解压并改名为 skills/jianying-editor
```

### Python 包

```powershell
python -m pip install -r .cursor\skills\jianying-koubo-video\requirements.txt
python -m pip install -r skills\jianying-editor\requirements.txt
```

## 6. 故障表

| 现象 | 处理 |
| --- | --- |
| `jianying-editor not found` | 跑 bootstrap 或设 `JY_EDITOR_ROOT` |
| 曼波 TTS 失败 | 确认剪映已登录；可暂改 `--voice yunxi` |
| 草稿目录缺失 | 先打开一次剪映专业版 |
| 新草稿首页看不见 | 退出剪映再开 / 进旧草稿再返回 |
| 云素材 403 | 脚本会回退本地 stills；可加 `--stills-dir` |
| 自动导出失败 | 11.x 请在剪映内手动导出 |
| 长字幕被裁切 | 使用 `make_jy_draft.py`（已换行）或 `agent_run` |

## 7. 检查清单（换机）

- [ ] 剪映专业版已装并登录  
- [ ] 本 skill 目录完整  
- [ ] `bootstrap_env.py` 成功 / `setup_check.py` 全绿  
- [ ] `examples/sample_script.txt` 跑通 `agent_run.py`  
- [ ] 剪映能打开生成的草稿名  

## 8. 版本限制

- 草稿写入：剪映 5.9～11.x 通常可用  
- 自动导出：仅对 ≤5.9 较稳  
- 不做：手机剪映、键鼠点「AI文字成片」、未登录扣积分云成片  
