---
name: jianying-koubo-video
description: >-
  在新电脑自动搭建环境，并把用户提示词或口播文案生成剪映专业版竖屏成片草稿与预览 MP4。
  支持先按场景 AI 出图（广角拉远、人物一致）再写入剪映草稿。默认曼波讲故事音色、9:16。
  当用户提到剪映成片、口播视频、图文成片、文案转视频、生成剪映脚本、换机搭建、
  Agent 控制剪映、分镜配图时使用。
---

# 剪映口播成片 Skill（可换机）

目标：**用户只给一句提示词或一份文案** → Agent 自动搭环境 →（可选 AI 分镜图）→ 写出/校验文案 → 生成**剪映草稿（脚本工程）** + 预览 MP4。

## Agent 必做顺序（禁止跳步）

1. 定位本 skill 根目录 `SKILL_ROOT`（本文件所在目录）。
2. 运行环境自检；失败则一键搭建：

```powershell
python <SKILL_ROOT>/scripts/setup_check.py
# 若有 FAIL：
python <SKILL_ROOT>/scripts/bootstrap_env.py --project-root <项目根>
```

3. 处理用户输入：
   - **只有提示词** → 先写口播文案（见「文案规范」）→ 存 `output/script_xxx.txt` → `score_script.py`，**<9 分必须重写**。
   - **已有完整文案** → 存 UTF-8 文件 → 可选打分。
4. **需要高质量画面 / 用户要「先出图再成片」** → 走 [docs/ai-stills-workflow.md](docs/ai-stills-workflow.md)（定妆 → 广角分镜图 → `stills/` → `agent_run`）。
5. 一键生成：

```powershell
python <SKILL_ROOT>/scripts/agent_run.py `
  --script <项目根>/output/script_xxx.txt `
  --draft-name "<简短中文名>" `
  --out <项目根>/output/<名>.mp4 `
  --mode both `
  --voice manbo `
  --storyboard sentence `
  --stills-dir <项目根>/output/<专题>/stills
```

有 `--stills-dir` 时自动用本地图做预览（不再落成 kinetic 字卡）。

6. 验收并告诉用户：
   - 剪映打开草稿 **`<draft-name>`**（必要时完全退出再开）
   - 预览 MP4 路径；**剪映 6+/11.x 请手动导出**
   - 抽帧确认画面 = stills；**不要**声称已自动点「AI文字成片」扣积分

## 用户一句话时怎么做

| 用户输入 | Agent 行为 |
| --- | --- |
| 「做个口播：xxx 主题」 | 写文案 → 打分 ≥9 → `agent_run.py` |
| 「用这份文案生成视频」+ 正文 | 存文件 → `agent_run.py` |
| 「先按场景生成图片再写剪映脚本」 | **AI stills 流程**（见 docs）→ `agent_run --stills-dir` |
| 「人物要一致 / 广角拉远」 | 定妆图 + 提示词锁 wide shot / camera pulled back |
| 「新电脑帮我配环境」 | 只跑 `bootstrap_env.py` |
| 「只要剪映草稿」 | `agent_run.py --mode draft` |
| 「换音色/比例」 | `list_options.py` 后改 `--voice/--ratio` |

## AI 分镜图硬规则（已验证）

1. **摄像头拉远、视角广**：剧情图默认 establishing / wide shot；人物占画面一半以下；禁止无必要大头特写。
2. **同名角色一致**：先定妆，再 `reference_image_paths` + 重复外貌关键词。
3. **镜序 = 文件名排序**：`01_….png` … `N_….png` 与文案行一一对应。
4. **验收**：预览 MP4 抽帧必须对得上 stills；对不上先查 `list_stock` / `--visual`。

细节与排错：[docs/ai-stills-workflow.md](docs/ai-stills-workflow.md)

## 如何生成「剪映脚本」（草稿工程）

「剪映脚本」= 写入剪映专业版草稿目录的可打开工程（旁白轨 + 画面轨 + 字幕轨 + 可选 BGM）。

主脚本：`scripts/make_jy_draft.py`（也可由 `agent_run.py` 调用）。

```powershell
# 推荐：先 TTS 填满 output/koubo_work，再写草稿
python <SKILL_ROOT>/scripts/generate_koubo.py --script 文案.txt --voice manbo --visual stock_local --storyboard sentence --stock-dir output/stills --out output/preview.mp4
python <SKILL_ROOT>/scripts/make_jy_draft.py `
  --script 文案.txt `
  --draft-name "口播成片" `
  --audio-dir output/koubo_work `
  --stills-dir output/stills
```

参数要点：

- `--script`：一行一句更稳；`sentence` 分镜与字幕换行已处理长句裁切
- `--audio-dir`：已有 `a_00.ogg`… 时复用，保证曼波一致
- `--stills-dir` / `--stock-dir`：本地 **jpg/png/webp/mp4**（Windows 已去重，避免错位）
- `--no-cloud`：纯本地画面
- 默认竖屏 `1080x1920`，音色默认曼波 `ICL_zh_female_manbo_jianying`

草稿位置（Windows）：

```text
%LOCALAPPDATA%\JianyingPro\User Data\Projects\com.lveditor.draft\<draft-name>\
```

## 环境搭建（Agent 自动）

完整说明见 [SETUP.md](SETUP.md)。自动化入口：

| 脚本 | 作用 |
| --- | --- |
| `scripts/bootstrap_env.py` | 装依赖、拉 `jianying-editor`、检查 FFmpeg、自检 |
| `scripts/setup_check.py` | 只检查不安装 |
| `scripts/agent_run.py` | 自检失败会自动 bootstrap，再生成 |

新电脑最低条件：Windows 10/11、能装 Python 3.10+、能装剪映专业版并登录一次、有网络。

## 文案规范

- 幽默 + 反认知 + 可执行；恐怖/剧情向也可，按用户题材
- 建议 200–600 字、8–25 行；一句一行
- UTF-8；结尾最好有互动问句（剧情向可省略）
- 写完执行：`python <SKILL_ROOT>/scripts/score_script.py 文案.txt`，口播向输出 `PASS` 再成片

示例提示词：`examples/sample_prompt.txt`  
示例文案：`examples/sample_script.txt`

## 默认参数

- 比例：`9:16`（1080×1920）
- 音色：`manbo`（曼波讲故事）
- 分镜：`sentence`
- 画面：有 stills → `stock_local`；否则 kinetic 预览 / 云端关键词

列出可选项：

```powershell
python <SKILL_ROOT>/scripts/list_options.py
```

## 能力边界（必须对用户说清）

| 能力 | 状态 |
| --- | --- |
| 自动搭环境 + 写剪映草稿 + 预览 MP4 | ✅ |
| AI 分镜配图（广角 + 人物一致）再入轨 | ✅（GenerateImage + stills） |
| 曼波等剪映原生 TTS | ✅（需本机登录过剪映） |
| 官方「AI文字成片」静默扣积分成片 | ❌ 未稳定；见 `docs/backend-api.md` |
| 键鼠点剪映窗口 | ❌ 禁止 |
| 剪映 11.x 自动导出成片文件 | ❌ 不稳；用户手动导出 |

## 关键文件

- [SETUP.md](SETUP.md) — 换机手册
- [docs/ai-stills-workflow.md](docs/ai-stills-workflow.md) — AI 分镜配图成功流程
- [docs/backend-api.md](docs/backend-api.md) — 官方接口调研（实验）
- `scripts/bootstrap_env.py` — 一键搭建
- `scripts/agent_run.py` — Agent 主入口
- `scripts/make_jy_draft.py` — 生成剪映脚本/草稿
- `scripts/generate_koubo.py` — TTS + 预览 MP4
- `scripts/score_script.py` — 文案打分
- `scripts/setup_check.py` — 环境自检
- `config/*.json` — 音色/比例/画面/分镜
