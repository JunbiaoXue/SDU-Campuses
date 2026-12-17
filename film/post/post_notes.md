> 这里记录原始制作过程。公开版保留总览图，单独审阅样帧需通过下方的 `--preview` 命令生成。

# 山东大学两校区分立电影 · 后期合成说明（`film/post/`）

「山海之间 / BETWEEN MOUNTAIN AND SEA」系列两支独立校园电影正片：
- **青岛校区《向海而书》/ A CAMPUS BY THE SEA**（崂山脚下、即墨鳌山湾畔 · 清透海滨空气感）
- **济南中心校区《钟鸣泉城》/ THE BELL OF JINAN**（泉城历城 · 暖象牙 + 石墨 + 克制山大红 / 铜金）

两片各 **1920×1080 @ 24fps、1080 帧 = 45.00 s、无黑帧**。本目录只写入自己的脚本、预览、总览与说明；未改动 `qingdao_film.py` / `jinan_film.py`、`renders/`、`graphics_frames/`、`audio/`、`common/` 及项目其他目录。输出写入每片自己的 `film/{city}/composed/` 与编码 MP4（见第 5 节）。

## 1. 文件清单

| 路径 | 说明 |
|---|---|
| `SDU-Campuses/film/post/post.py` | 主程序：CLI、`--check`、缺帧预检、多进程、断点续跑、所有合成、总览、合并编码入口 |
| `SDU-Campuses/film/post/post_utils_sdu.py` | 独立实现：timeline 读取、字体/排版、字幕块、scrim、两城区电影调色 Look、letterbox HUD bars、标题时序、占位 graphics |
| `SDU-Campuses/film/post/post_preview/` | 82 张审阅样帧（每片 41）：`preview_{city}_{frame:05d}_{shot}.jpg`，1920×1080 q95 |
| `SDU-Campuses/film/post/post_contact_qingdao.jpg` | 青岛片 4×4 终审总览（1920×1382，全部 `composed/` 成片帧） |
| `SDU-Campuses/film/post/post_contact_jinan.jpg` | 济南片 4×4 终审总览（1920×1382，含从 timeline 动态取的济南各镜 label，修正了早期误用青岛标签的问题） |
| `SDU-Campuses/film/post/post_contact_both.jpg` | 两片上下拼合总览 1920×2764 |
| `SDU-Campuses/film/post/post_notes.md` | 本文件 |
| `SDU-Campuses/film/post/encode.sh` | 合成最终 MP4：composed 帧 + `audio/score.wav` → 每片目录 `SDU_{Qingdao,Jinan}_Campus_Film_1080p.mp4` |
| `SDU-Campuses/film/qingdao/composed/00000.jpg … 01079.jpg` | 青岛片最终合成帧（1080 张，JPEG q95 4:4:4） |
| `SDU-Campuses/film/jinan/composed/00000.jpg … 01079.jpg` | 济南片最终合成帧（1080 张） |
| `SDU-Campuses/film/qingdao/composed_contact.jpg` · `jinan/composed_contact.jpg` | 每片成片帧总览（与 post_contact_* 同图；按 lead 要求另存） |
| `SDU-Campuses/film/qingdao/SDU_Qingdao_Campus_Film_1080p.mp4` · `jinan/SDU_Jinan_Campus_Film_1080p.mp4` | 最终编码成片（见第 5 节 ffprobe / 哈希） |

## 2. 运行命令

```bash
cd SDU-Campuses/film/post

# 最终合成（两片各 1080 帧；默认 4 workers，最多 8；实测 6 workers 28.9 s 完成 2160 帧）
python3 post.py --render --workers 6 --strict
python3 post.py --render --city qingdao --workers 6 --strict     # 只编一片
python3 post.py --check                                          # 输入就绪检查；全齐 exit 0
python3 post.py --preview --workers 4                            # 41 样帧/片 -> post_preview/
python3 post.py --preview 168,360,915                            # 指定帧（可 --city qingdao/jinan）
python3 post.py --frames 645 --city jinan                        # 等价于 --preview
python3 post.py --render --frames 168 --out-dir /tmp/test        # 真实输入子集
python3 post.py --contact                                        # 重建三张总览（优先 composed 帧）
./encode.sh qingdao jinan                                        # 合成两片 MP4（需 audio/score.wav）
```

- `--render` 默认 `--city both`，输出 `film/{city}/composed/{frame:05d}.jpg`（0–1079），JPEG q95、`subsampling=0`（4:4:4）；`--force` 覆盖，否则已存在帧自动跳过（断点续跑，临时文件 + `os.replace` 原子写入）。
- `--frames` 子集或 `--preview` 默认命名 `post_preview/{render|preview}_{city}_{frame:05d}_{tag}.jpg`；`--out-dir DIR` 改为规范 `xxxxx.jpg`（多城时写入 `DIR/{city}/`）。
- 缺输入：`--strict` 动手前列出 `[MISSING] {city} renders/graphics (N): 区间` 并 exit 2、不写文件；非 strict 仅合成可合成帧、结尾 exit 2。
- 退出码：0 成功；1 个别帧合成错误；2 参数/字体/输入缺失。
- `--check` 检查 fonts、每片 renders 870/870（120–989）、graphics 210/210（0–119、990–1079）、composed 计数；全部就绪 exit 0。

## 3. 时间轴与包装

- 结构：`0–119` 片头（1920×1080 motion-graphics，原样读 PNG → JPEG q95）；`120–989` 九镜 EEVEE 3D 源（1920×960 原生 2:1 → 置于 1920×1080 画布 y=60..1019，上下各 60px 电影边条）；`990–1079` 片尾卡（1920×1080，原样）。两片镜头边界一致：120/210/300/420/510/600/690/780/870/990。
- 片头/片尾 **不叠任何新字幕、HUD 或调色**（仅 PNG→JPEG q95 转存），保留 motion-graphics 的标题与版式；开场 0–119、收尾 990–1079 与 3D 段通过边界 dissolve 相接。

### 3.1 边条与常驻 HUD（全部在 60px 黑边内，不挡画面）
- 上边条 60px：左 `SHANDONG UNIVERSITY │ 山东大学`（Avenir Medium 12 字距 3.0 + 细竖线 + Hiragino W3/W6 12，暖白 74%）；右 `山海之间 / BETWEEN MOUNTAIN AND SEA`（12px 字距 2.8，暖白 68%）。下边条左：片名宋体 Black 24（渐变暖白→城色）+ 细竖线 + 英文片名 Avenir Medium 12（字距 3.2，accent 88%）；下边条右：`{city_zh}  {coords}`（暖白 68%）。两端留 64px 安全边距。
- 边条为极轻城色墨渐变 + 静态细颗粒（σ≈0.85），画幅内侧 1px accent 细线（42% 混入）。
- 下边条正中：**九镜进度刻度**（每镜一格，当前格 accent 加宽/点亮，已放格暖白 46%，未到 18%）；每帧由当前 shot 索引切换，动态小层直接 alpha 合成。
- 城色 identity：青岛 accent = 沙金 `#ECCC94` → 海玻璃青 `#7ECFD3`；济南 accent = 铜金 `#DEAB76` → 山大红 `#C05044`。边条和标题共用同组 city accent，与各自调色呼应。

### 3.2 逐镜双语字幕（全部取自 `common/timeline.json`）
- 版式（新设计，非 SJTU 的菱形金线；**左侧 2px 城色渐变竖条**贯穿整块）：
  1. 英文 eyebrow：`{n}  /  {label_en}`（Avenir Demi 17px，tracking 3.9，accent 金/铜色）；
  2. 中文主标题：`caption_zh`（Songti SC Black，常规镜 68px、序章 76px、终章 82px；tracking 1.8/2.6；暖白→暖象牙渐变）；
  3. 英文副题：`caption_en.upper()`（Avenir Medium 19px，tracking 2.3，大写，暖白 90%）；
  4. 终章额外：居中细分割线 + 系列落款 `山海之间  ·  BETWEEN MOUNTAIN AND SEA`（Avenir Medium 14 + Hiragino W6 14，tracking 3.2，accent 92%）。
- 软影（8.5px 暖黑 58% 偏移 3px + 2px 紧影 42%）；块随同透明度淡入淡出、上滑 14px ease-out-cubic，淡出时额外上移 5px。
- 布局按镜头内容避让：**序章（01）`top_left`**（x=110, 顶 104，落在上方灰棚拍留白 / 航拍画面左上），**常规 7 镜 `bottom_left`**（块底 968，主体建筑/地标在画面中上或右侧），**终章（09）居中**（cx=960, 底 958）。均在 timeline 同一套镜头边界下手工选定。
- 逐镜文案/时间（两片同一组帧界；淡入/淡出包络由 shot 参数驱动）：

| # | 帧范围 | 布局 | 淡入 | 淡出窗口 | 完全为 0 | 中文主标题 / 英文（两片分别） |
|---|---|---|---|---|---|---|
| 01 | 120–210 | top_left | 132–149 | 183–198 | 199–210 | Q: 山海之间，学府初现 / J: 山海之间，钟声初鸣；PROLOGUE |
| 02 | 210–300 | bottom_left | 220–233 | 279–290 | 291–300 | Q: 西门 · 山海之门 / J: 正南门 · 怀抱 |
| 03 | 300–420 | bottom_left | 310–323 | 399–410 | 411–420 | Q: 图书馆 · 红瓦上的光 / J: 大成广场 · 水木相映 |
| 04 | 420–510 | bottom_left | 430–443 | 489–500 | 501–510 | Q: 博物馆 · 鼎承古今 / J: 文理图书馆 · 大城之书 |
| 05 | 510–600 | bottom_left | 520–533 | 579–590 | 591–600 | Q: 综合体育馆 · 碧波帆影 / J: 知新楼 · 钟鸣泉城 |
| 06 | 600–690 | bottom_left | 610–623 | 669–680 | 681–690 | Q: 会文广场 · 双楼对望 / J: 文渊林 · 法桐隧道 |
| 07 | 690–780 | bottom_left | 700–713 | 759–770 | 771–780 | Q: 华岗苑 · 振声苑 · 红瓦院落 / J: 体育场 · 刀片体育馆 |
| 08 | 780–870 | bottom_left | 790–803 | 849–860 | 861–870 | Q: 凤凰居 · 红瓦生活区 / J: 稷下广场 · 智泉叠水 |
| 09 | 870–990 | center | 882–899 | 963–978 | 979–990 | Q: 终章 · 向海而书 / J: 终章 · 山高水长 |

  英文副题使用各镜 `caption_en` 全大写；`label_en` 进 eyebrow；中文均为 `caption_zh`。逐镜完整 18 条文本验证在画面全宽内（最长中文 15 字 `华岗苑 · 振声苑 · 红瓦院落` ≈ 909px）不折行、不出界、无豆腐块。所有字幕在相邻 cut 回弹/溶解窗口前均已回到 0，不会跨镜叠加。
- scrim：墨色底用各城 `ink`（青岛深青蓝 / 济南暖墨），`bottom_left` 从画面 53.5% 高度向下平滑（左重右轻，峰值 α≈0.86），`top_left` 左上角柔和渐变（`0.70·ax^1.35·ay^1.2`），`center` 自 49.5% 高度向下峰值 0.90 且中央更沉；scrim 随字幕同一透明度包络进出，绝不跨镜残留。修复了首版 scrim 帧本地坐标漏加 60px 顶边偏移的问题（首轮审阅发现英文副题贴亮底；已修正并重生成所有最终帧与预览）。

### 3.3 转场（克制、无额外运镜）
- **3D 镜头硬切 + 曝光呼吸**（5 帧，±0.208s）：切点 `210/300/420/510/600/690/780/870`。以切点为 d=0：d=-2..+2 的亮度系数 `[0.978, 0.947, 0.905, 0.957, 0.985]`，并叠相应 warm screen（0–0.07，切点帧最高）。切点前渐暗、切后一帧内回暖，无 ghost、无速度斜坡、无运镜改动；切点窗口内字幕均为 0。
- **片头→S1（119→120）与 S9→片尾（989→990）**：4 帧时间重映射柔和 dissolve。窗口 `118–121`（入 S1 权重 0.08/0.32/0.68/0.92）与 `988–991`（入片尾同权重）；取本侧当前帧与对方边界帧（`119` / `120` / `989` / `990`）`Image.blend`，另加 `sin(πw)·0.12` 的暖色 screen 亮度呼吸。实际素材里片头 118–119 自带淡出到暖白，S1 120 起从白中浮现，衔接自然；片尾 990 起由暗入，同为柔和亮度桥。992 起为原始片尾卡。
- 未在 0 或 1079 添加额外闪白。

### 3.4 分校区调色（`Look(city)`）
- 时间轴内全部 3D 帧统一：S 曲线轻对比、轻微饱和、暖高光 / 冷阴影、极淡 bloom、椭圆暗角、固定种子细颗粒（σ=1.5，12 张 tile，按帧轮换；暗角 `1-k·r^2.1`）。
- **青岛《向海而书》**：对比 c=0.15，饱和 ×1.11；通道曲线高光偏冷青蓝（B+0.026、G+0.014）、阴影深青墨；WB R×1.006 / G×1.004 / B×1.018；bloom 0.30（1/4 分辨率 σ≈5.2）；vignette 0.135。目标 = 清透海风、保留红瓦陶土 / 象牙石墙 / 蓝海，肤色不适用。
- **济南《钟鸣泉城》**：对比 c=0.16，饱和 ×1.075（更克制，防山大红过艳）；高光暖象牙 + 阴影石墨（R+0.026/texture warm，WB R×1.016 / B×0.979）；bloom 0.30、σ≈5.4；vignette 0.155。
- **文渊林（jinan `j06_wenyuan`，600–689 帧）专项**：在通用济南调色后再套提亮曲线 `x^0.86 × 1.105`（R×1.045 / G×1.012 / B×0.93，暗部/中间调抬高约 25–30%，高光不漂白），并 screen 叠加暖色林间光晕（中心偏右上，峰值 ~0.17，暖金 255/212/143）；保留暗林气氛又让法桐隧道与林间路清晰温暖。预览 645 帧已审阅通过。
- 细颗粒只加在 3D 画面上，不叠加到 graphics 片头/片尾；HUD bars 自带静态微颗粒。

## 4. 测试与验收记录

- **首轮样帧**（`--preview`，files 见 `post_preview/`）：每片 41 帧 = 片头 0060 + 九镜各 3 时刻（淡入中 / 全显 / 淡出中：`140,168,190 / 226,255,284 / 316,360,404 / 436,465,494 / 526,555,584 / 616,645,674 / 706,735,764 / 796,825,854 / 890,915,970`）+ 边界/切点/片尾 `119,120,210,300,420,510,600,690,780,870,990,1035,1079`。全部 1920×1080，逐镜检视字幕/调色/法桐林提亮通过；首轮发现并修复 scrim 60px 偏移后已全量重出预览。
- **真实输入全量 `--render --workers 6 --strict`**：`finished in 28.9 s`（约 **74.8 f/s**，两片共 2160 帧），`composed=2160, errors=0, exit 0`；输出：
  - `film/qingdao/composed/` 1080/1080（00000–01079），JPEG q95 4:4:4，体积 167KB–1165KB，均 762KB，共 ~804MB；
  - `film/jinan/composed/` 1080/1080，175KB–1085KB，均 750KB，共 ~791MB；
  - 抽查含首尾/边界/切点的 54+ 帧均 1920×1080 JPEG；两次全量输出与 `--check` 一致、无缺帧、无合成错误。
- **`--check`**：两片 renders 870/870、graphics 210/210、fonts OK → `READY for --render`（exit 0）。
- **边界/切点抽检**：`post_preview/preview_{qingdao,jinan}_00119/00120/00121/...`（及 composed 同帧）确认 118–121 从片头白场柔和过渡至 S1，988–991 由 S9 向片尾暗场柔和过渡；210/420/600 切点呼吸自然无闪白过曝、无字幕残留。
- **总览**：`post_contact_qingdao.jpg` / `post_contact_jinan.jpg` / `post_contact_both.jpg`（1920×1382 / 1920×2764）由 `composed/` 终帧生成，全部芯片标 `FINAL`（片头/片尾标 `GFX`）；济南各镜 label 已按 timeline 动态读取（正南门 / 大成广场 / 文理图书馆 / 知新楼 / 文渊林 / 体育场 / 稷下广场）。并另存 `film/{city}/composed_contact.jpg`。
- 字体：Songti SC Black / Hiragino Sans GB W3+W6 / Avenir Next Regular·Medium·Demi 三套均就绪；中文、`·`、`「」`、逗号、英文全部正常，无 tofu。

## 5. 最终 MP4 编码

`./encode.sh qingdao jinan` 使用两片 `composed/%05d.jpg` + `audio/score.wav`（48kHz 立体声 PCM，45.000s）→
- `SDU-Campuses/film/qingdao/SDU_Qingdao_Campus_Film_1080p.mp4`
- `SDU-Campuses/film/jinan/SDU_Jinan_Campus_Film_1080p.mp4`

编码参数与 SJTU 正片一致：libx264 High@4.2、`-crf 16 -preset slow`、yuv420p limited、BT.709 primaries/trc/matrix，`-x264-params keyint=48:min-keyint=24:scenecut=40:bframes=3:ref=4`；音频 AAC-LC 256k 48kHz stereo；`-t 45.0 -movflags +faststart`；写入片名/author/comment 元数据。结果（时长、码率、哈希、解码校验）见下方「编码结果」小节。

### 编码结果（已实际编码并校验）

| 项目 | 青岛《向海而书》 | 济南《钟鸣泉城》 |
|---|---|---|
| 文件 | `film/qingdao/SDU_Qingdao_Campus_Film_1080p.mp4` | `film/jinan/SDU_Jinan_Campus_Film_1080p.mp4` |
| 文件大小 / 总码率 | 115,596,399 B（~110.2 MiB），20.55 Mb/s | 103,983,316 B（~99.2 MiB），18.49 Mb/s |
| 视频 | H.264 High@L4.2, yuv420p, 1920×1080, 24/1 fps, bt709 primaries/trc/matrix, tv range, ~20.28 Mb/s | H.264 High@L4.2, yuv420p, 1920×1080, 24/1 fps, bt709, tv range, ~18.22 Mb/s |
| 音频 | AAC-LC, 48 kHz, stereo, ~261 kb/s | AAC-LC, 48 kHz, stereo, ~260 kb/s |
| 时长 | 45.000000 s | 45.000000 s |
| 全片解码 | `ffmpeg -v error -i ... -f null -`：**0 错误**（exit 0） | 同，**0 错误** |
| 响度（EBU R128） | **−15.0 LUFS**，LRA 4.9 LU，真峰值 −3.2 dBFS | **−15.0 LUFS**，LRA 4.2 LU，真峰值 −3.6 dBFS |
| SHA-256 | `ba12137738a0e2f804b0c3ba48039e7df18bafd56d9bc9c41a4d66f99381a607` | `fd1ca297d8bd036ca12d727238c79fd27037747983fc0559d1d1d32af3e166e2` |

复现命令：`cd film/post && ./encode.sh qingdao jinan`（需系统 ffmpeg；输出如上两路径，约 1–2 分钟）。


### 最终 graphics 刷新后重编（2026-12-16 17:33–17:38）
motion-graphics 于 17:28–17:29 覆盖全部 420 张 graphics_frames（修复右上 North 箭头缺字）。随后已执行：
- `python3 post.py --render --workers 6 --strict --force`：两片 2160 帧全量重合成（composed 时间 17:33:30–17:34:46，0 错误，exit 0）；引入新 graphics 的片头 0–119、片尾 990–1079 及边界 118–121 / 988–991 全部使用最终 PNG（校验 composed/00060.jpg 与最终 graphics_frames/00060.png 平均色差仅 0.99，JPEG 量化级）。
- `python3 post.py --contact`（17:35:20–21）+ 复制 `composed_contact.jpg`（17:35:21），终审总览已用刷新后的成片帧；`--preview --force`（17:36）同步刷新 82 张样帧中的首尾/边界帧。
- `./encode.sh qingdao jinan` 重编（mp4 mtime：青岛 **17:36:48**、济南 **17:37:53**，均晚于最终 graphics）：新 SHA-256 如表中 `ba121377…a607` / `fd1ca297…6e2`；大小 115,596,399 B / 103,983,316 B；视频码率 20.28/18.22 Mb/s；音频 261/260 kb/s；duration 45.000000s；全片解码 0 错误；响度仍 −15.0 LUFS，true peak −3.2/−3.6 dBFS；H.264 High@L4.2 yuv420p 1920×1080 24fps BT.709 tv + AAC-LC 48k stereo。旧哈希作废，以本表为准。


---
**Lead 交付备注（2026-12-16）**：最终 QA/编码通过后，为交付体积已清理逐帧中间产物 `film/{city}/renders/`、`graphics_frames/`、`composed/`（可用 `film/README.md` 的重跑命令完整重建）。保留最终 MP4、音频、海报、contact、post_preview、脚本、本文档与 QA。


---

## v2 抗闪烁重渲重编（2026-12-17 10:00–10:48）

用户反馈 v1 播放时多栋建筑闪点。根因见 `film/qa/flicker_diagnosis.md`：v1 的 3D 源渲染仅 **12 TAA samples**，EEVEE Fast-GI/阴影随机采样残差大；`post` 的调色/颗粒不是主因。修复不改运镜/文案/配乐/片头片尾脚本：

- `film/common/film_lib.py --render` 改为 `taa_render_samples=int(os.environ.get('SDU_FILM_SAMPLES','64'))`（默认 64，与过审静帧一致）；重渲 `film/qingdao/renders` 870/870（`render_64s.log`，RENDER_DONE 2378.3s）和 `film/jinan/renders` 870/870（`render_64s.log`，RESUME+RENDER_DONE 2691.0s）；日志打印 `RENDER_SAMPLES 64 (TAA, EEVEE)`，0 error。
- `python3 motion/make_motion.py --mode all --workers 2` 重建 420 帧最终 graphics（仍含 `NORTH / METRIC` 字形修正）；`post.py --render --city qingdao --workers 4 --strict --force`（66.8s，1080/1080，0 error）与 `--city jinan --workers 6`（21.0s，1080/1080，0 error）读取新 64-sample renders，重出 `composed`、contact、preview；`./encode.sh qingdao` / `jinan` 重编同名 MP4。
- **v2 最终成片**（顶层同名文件已同步覆盖；旧 v1 SHA 作废）：

| 项目 | 青岛《向海而书》v2 | 济南《钟鸣泉城》v2 |
|---|---|---|
| 文件大小 / 总码率 | 105,058,677 B（~100.2 MiB），18.68 Mb/s | 94,875,919 B（~90.5 MiB），16.87 Mb/s |
| 视频码率 | 约 18.41 Mb/s | 约 16.60 Mb/s |
| SHA-256 | `d7b0b1e66aa54f8d1e839b404575e6536ec6afdea2b01008fc4c26db6698cd1a` | `8e0ba7de99bf61af937a310ced90c16ef80766938820993515b27881ffc06c07` |
| 解码 / 响度 | 全片解码 0 error；−15.0 LUFS；LRA 4.9 LU；true peak −3.2 dBFS | 全片解码 0 error；−15.0 LUFS；LRA 4.2 LU；true peak −3.6 dBFS |
| 规格 | 1920×1080 / H.264 High@L4.2 / yuv420p / BT.709 tv / 24fps / 1080 帧 / 45.000s；AAC-LC 48k stereo ~261kb/s | 同规格；AAC-LC 48k stereo ~260kb/s |

- 验收：`film/qa/final_qa.json`（v2）、`film/qa/flicker_12spp_vs_64spp.jpg` 旧/新放大对照、`film/qa/{city}_transitions.jpg` 与 `{city}_final_renders_contact.jpg`（v2 抽检）。重渲 64spp 的原始帧墙面光滑、边线稳定；v2 合成/编码后同一立面相邻帧不再有 v1 的大块随机深浅斑点。
- 体积清理：最终 QA 后再次删除 `renders/`、`graphics_frames/`、`composed/`；保留最终 MP4、contact、preview、audios、scripts、notes、QA。重跑顺序见 `film/README.md`。
