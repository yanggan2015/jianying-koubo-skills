# AI 分镜配图 → 剪映草稿（已验证可跑通）

当用户要求「先按场景生成图片再写剪映脚本 / 人物要一致 / 画面要符合剧情」时，**不要**只用 kinetic 字卡；按本流程。

## 成功链路（顺序固定）

1. 文案一行一句 → `output/<专题>/script.txt`（建议 12–22 镜）
2. 写 `scene_prompts.json`：风格锁 + 角色锁 + 每镜提示词
3. 用 Cursor `GenerateImage` 先出 **角色定妆图**（织女/男主/关键生物…）
4. 再按镜生成 **9:16** 剧情图；有人的镜必须 `reference_image_paths` 挂定妆图
5. 图片拷到 `output/<专题>/stills/`，文件名 `01_xxx.png`…`19_xxx.png`（排序即镜序）
6. 成片：

```powershell
python <SKILL_ROOT>/scripts/agent_run.py `
  --script output/<专题>/script.txt `
  --draft-name "<中文草稿名>" `
  --out output/<专题>/preview.mp4 `
  --mode both `
  --voice manbo `
  --storyboard sentence `
  --stills-dir output/<专题>/stills `
  --no-cloud
```

有 `--stills-dir` 时，`agent_run` 会自动把预览画面切到 `stock_local`（避免 kinetic 占位卡）。

7. 验收：从预览 MP4 抽帧，与 `stills/0N_*.png` 对照；剪映打开草稿核对素材路径。

## 镜头强制规则（用户反馈：场景太小）

每张剧情图提示词**必须**包含广角/拉远约束，禁止默认大头特写占满画面：

- 必加英文锁：`wide shot, camera pulled back, wide angle, full environment visible, characters occupy less than half the frame, establish the scene, cinematic establishing shot`
- 中文意图：**摄像头拉远、视角广、先看清场景再看人**
- 除非文案明确要「特写脸/手部关键物」，否则禁止 `extreme close-up` / `tight portrait filling frame`
- 竖屏 9:16 仍要留足上下环境（天、地、建筑、星河、河岸等）

推荐 style_lock 模板：

```text
cinematic Chinese mythic horror, cold silver-blue palette, dense mist,
wide shot, camera pulled back, wide angle, full environment visible,
characters small-to-medium in frame, high detail film still, no text, no watermark, vertical 9:16
```

## 人物一致性

| 步骤 | 做法 |
| --- | --- |
| 定妆 | 每人一张 3:4 正面参考，锁脸、发色、额饰、服装色 |
| 分镜 | 提示词重复同一外貌关键词 + `reference_image_paths` |
| 质检 | 抽 3–5 镜读图：同名角色是否可一眼认出 |

## 常见翻车（已修进脚本）

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| 预览全是「AI 口播分镜」色卡 | `--visual kinetic` 且未用 stills | 传 `--stills-dir`；或 `--visual stock_local` |
| 旁白与画面错位、每两镜同一图 | Windows 下 `*.png`/`*.PNG` 重复 glob | `list_stock` 已按后缀去重 |
| 草稿有图、预览没图 | 预览只认视频素材 | `list_stock` 已支持 png/jpg/webp |

## 能力边界

- ✅ 本地 stills + 曼波 TTS + 剪映草稿 + 预览 MP4
- ❌ 不要声称已静默调用官方「AI文字成片」扣积分
- ❌ 禁止键鼠操控剪映窗口；导出请用户手动
