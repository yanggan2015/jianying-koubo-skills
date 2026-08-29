# 剪映「AI文字成片」后台接口调研

> 更新：2026-08-30。基于本机剪映专业版 **11.3.0** 客户端字符串与 HTTP 探测。  
> **不再使用键鼠/OCR。**

## 结论

| 路线 | 状态 | 说明 |
| --- | --- | --- |
| 国内剪映私有 HTTP | **已定位路径，可连通** | 需登录态 + 正确请求体；完整字段仍需一次真实抓包补全 |
| CapCut 国际 ChatGPT Plugin | **可调用** | `POST https://www.capcut.com/lv/v1/draft/text_to_video/link`；英文内容；非国内「AI文字成片」 |
| 社区 capcut-mate / protocol-service | **草稿 JSON，不是官方成片云** | 写本地草稿，不等于 Seedance/在线素材库成片 |
| 键鼠点 UI | **停用** | 按产品要求不再使用 |

## 国内主域名

客户端 keepalive / 调度里的主站：

- `https://lv-pc-api.ulikecam.com`
- IDC 重定向常见：`lv-pc-api-sinfonlinec.ulikecam.com`、`lv-pc-api-lf.ulikecam.com`
- 商业积分：`https://commerce-api.faceu.mobi`
- 设备配置：`User Data/TTNet/tt_net_config.config` 内 `device_id`

## 「文字成片」相关路径（客户端硬编码）

```
POST /lv/v1/text_to_video/submit_generate_video_task
POST /lv/v1/text_to_video/query_generate_video_task
POST /lv/v1/text_to_video/parse_article_url
POST /lv/v1/text_to_video/prompt_to_text
```

新版 Web「AI文字成片」还可能走：

```
POST /lv/v1/capflow/submit
POST /lv/v1/capflow/query
POST /lv/v1/capflow/cancel
POST /lv/v1/capflow/history_task
POST /lv/v1/common_task/new
POST /lv/v1/common_task/query
POST /lv/v1/common_task/cancel
POST /lv/v1/common_task/sync
```

埋点字段名（用于推断请求体，非完整 schema）：

- `ai_text_to_video_tool_script_content`
- `ai_text_to_video_tool_style_id` / `style_name`
- `ai_text_to_video_tool_tone_id` / `tone_category`
- `ai_text_to_video_tool_aspect_ratio`
- `ai_text_to_video_tool_music_id`
- `ai_text_to_video_tool_task_id` / `plan_id`

## 本机实测

1. `submit_generate_video_task`：HTTP 200，`ret=0`，返回 `event_id` + `query_config`（即使 body 残缺也会给 id，**不能当作成片成功**）。
2. `query_generate_video_task`：无有效任务时 `ret=1186`（query fail）或 `1184`（data not ready）；未登录时曾出现 `1005 auth failed`。
3. `capflow/submit`：错误 body → `ret=1000 param invalid`（说明接口活着，差正确 JSON）。
4. `get_user_info`：仅带 Cookie 时常 `1014 system busy`（缺客户端签名/完整头更常见）。

CapCut 国际插件（对照）：

```http
POST https://www.capcut.com/lv/v1/draft/text_to_video/link
Content-Type: application/json

{"title":"...","content":"<English, <3000 chars, no CR>","aspect_ratio":"9:16"}
```

英文示例可返回 `data.link`；中文长文案实测 `ret=200206` 且 `link` 为空。

## 鉴权线索

登录 Cookie 域名：`.ulikecam.com` / `.jianying.com`  
常见名：`sessionid`、`sessionid_ss`、`sid_tt`、`uid_tt`、`odin_tt`、`sid_guard`  
CEF Cookie 库为 Chromium `v10` 加密；密钥在：

`%LOCALAPPDATA%\JianyingPro\User Data\CEF\LocalPrefs.json` → `os_crypt.encrypted_key`

剪映托盘日志里偶发明文 cookie（勿提交到 git）。

## 要把官方成片真正跑通，还差什么

1. 用 Fiddler / mitmproxy / Proxyman **抓一次**你在客户端点「生成视频」的完整请求：
   - URL（确认是 `text_to_video/*` 还是 `capflow/*`）
   - 全部 Request Headers
   - Request Body JSON
2. 把抓到的样例（可打码 token）放进 `docs/captures/`，再接到 `scripts/jy_text_to_video_api.py` 做 replay。
3. 积分不足时接口仍会失败——需余额 ≥ 本次消耗（或改在线素材库等低消耗配置）。

## 与本地草稿路线的关系

`generate_koubo.py` / `jianying-editor` 仍可写草稿 + TTS；**画质不等于**官方 AI文字成片。  
要官方画质，必须走上文云端接口（或你手动在客户端生成后导出）。
