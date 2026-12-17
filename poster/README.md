# 《山海之间》青岛 × 济南 · B站联合封面

**只做封面**：一张 4:3 的联合海报封面，不改动、不生成任何视频。

![4:3 联合封面预览](cover_preview_1200x900.jpg)

## 交付文件（上一级目录）

| 文件 | 规格 | 用途 |
|---|---|---|
| [SDU_Qingdao_Jinan_Cover_4x3_2400x1800.jpg](../SDU_Qingdao_Jinan_Cover_4x3_2400x1800.jpg) | **2400×1800（4:3）**，JPEG q95, 4:4:4, RGB, sRGB ICC, progressive, **1.13 MB** | **主交付：B站 4:3 封面直接上传**（<5MB；≥1200×900 推荐下限的 2 倍） |
| [SDU_Qingdao_Jinan_Cover_4x3_2400x1800.png](../SDU_Qingdao_Jinan_Cover_4x3_2400x1800.png) | 2400×1800 无损 PNG, RGB, sRGB ICC, 4.2 MB | 无损母版/后期改字；<5MB 也可上传 |
| [SDU_Qingdao_Jinan_Cover_16x9_2400x1350.jpg](../SDU_Qingdao_Jinan_Cover_16x9_2400x1350.jpg) | 2400×1350（16:9），1.0 MB | **可选同设计 16:9 同步尺寸**：从 4:3 的中心安全带 y=225..1575 精确裁出；B站播放页/双比例位需要 16:9 时直接上传这张，避免平台自动裁错 |
| [SDU_Qingdao_Jinan_Cover_16x9_2400x1350.png](../SDU_Qingdao_Jinan_Cover_16x9_2400x1350.png) | 2400×1350 无损 PNG | 16:9 无损版 |

> **尺寸口径**：B站网页/客户端封面常用 4:3（如 1200×900 起的列表卡）与 16:9（播放页）两种尺寸；上传接口接受 JPEG/PNG、单图 ≤5MB、最低约 960×600（建议 ≥1146×717）。本封面按用户要求以 **4:3 2400×1800** 为主交付，并额外给了一张**同一设计的 16:9 安全裁切**。所有主标题、两校画面主体、学校信息、两片片名与「青岛 × 济南」都放在中央 2400×1350 安全带内，16:9 裁切不丢信息；页脚小字仅在 4:3 完整版出现。

## 设计

- **左半｜青岛校区《向海而书》**：红陶瓦四坡屋顶 + 暖象牙石材 + 蓝绿玻璃采光顶的图书馆（裁自 `Qingdao/renders/02_hero_图书馆_红瓦石材采光顶.png`）。冷调海气、红瓦与青绿玻璃。
- **右半｜济南中心校区《钟鸣泉城》**：白色高层钟塔知新楼与 B/C 翼（裁自 `Jinan/renders/02_hero_知新楼.png`）。暖金空气、象牙白塔身。
- **中央**：系列主标题 **山海之间 / BETWEEN MOUNTAIN AND SEA** 横跨双联竖缝；下方以 **青岛 × 济南** 作为两校联合识别，`一校两城 · 山海相望` 作副标。
- **底部双片名校**：`01 青岛校区 · 向海而书 / A CAMPUS BY THE SEA`、`02 济南中心校区 · 钟鸣泉城 / THE BELL OF JINAN`，左右对称，各配朱砂印章「青岛」「济南」；中央朱砂印「山海」点题。
- **统一语法**：沿用《山海之间》电影字体——宋体 Black 大标题（象牙→暖金渐变）、Avenir Next 英文大写宽字距、Hiragino/华文黑体小标签；深海青（青岛）与墨褐（济南）底部渐变、等深/等高线暗纹、细金线接缝与菱形节点、轻微统一胶片颗粒（σ=0.8/255）。
- **缩略图可读性**：已生成 480×360 缩略预览检查——`山海之间` 为主视觉，两座地标（红瓦图书馆/白塔钟楼）、两侧片名与中央 `青岛 × 济南` 在小图仍可辨。
- 使用到的源素材副本位于 `poster/assets/`（`qingdao_library.png`、`jinan_zhixin.png`），未改动原模型/成片/原海报。

## 重新生成

先在 `SDU-Campuses/poster/` 下：

```bash
# 1) HTML/CSS -> 2400×1800 原始截图 PNG（Chromium headless；仅构建时需要 Playwright/Chrome）
node render_cover.js master_2400x1800_raw.png
# 2) 加极轻颗粒、写 sRGB ICC、导出 JPEG/PNG 与 16:9 安全裁切 / 缩略预览
python3 finalize_cover.py
```

- `cover.html`：设计唯一源文件（所有坐标/字号/颜色/渐变/两层 SVG 等高线暗纹）。画布固定 2400×1800。
- `render_cover.js`：使用已有 Playwright Chromium，精确 viewport 2400×1800、DPR 1、`--force-color-profile=srgb` 截图；优先使用本地 `playwright-core`（`npm install playwright-core`，并安装 Chromium）；若本地没有，则回退 `WORKSPACE/openworld_film/node_modules/playwright-core`。字体用 macOS 系统字体（Songti SC / Avenir Next / Hiragino Sans GB），无需外链资源。
- `finalize_cover.py`：Pillow 读 raw，加 monochrome grain σ=0.8，嵌 sRGB ICC，JPEG q95/4:4:4/optimize/progressive；从 4:3 版裁 `(0,225,2400,1575)` 得 16:9 伴侣版；输出 1200×900/480×360 预览。
- 文字内容：`山东大学 / SHANDONG UNIVERSITY` · `CAMPUS FILMS · 2026` · `山海之间 / BETWEEN MOUNTAIN AND SEA` · `青岛 × 济南` · `一校两城 · 山海相望` · `01 青岛校区 · 向海而书 / A CAMPUS BY THE SEA` · `02 济南中心校区 · 钟鸣泉城 / THE BELL OF JINAN` · 页脚 `山东大学 · 青岛校区 × 济南中心校区 · 原创校园数字孪生电影 / A CAMPUS FILM SERIES / SHANDONG UNIVERSITY / 2026`。
- 说明：封面为原创非官方同人视觉；校园模型与渲染画面为程序化再创作（OSM 底图 ODbL；非测绘），文字为宣传文案，不代表官方标识或官方发布。
