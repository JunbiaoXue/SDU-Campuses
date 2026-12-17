# 山海之间 · 山东大学校园电影
## 两支独立正片 · 2:1 宽银幕 · 无 FPV · **v2 抗闪烁版**

![青岛《向海而书》海报](../SDU_Qingdao_Campus_Film_Poster.jpg)

![济南《钟鸣泉城》海报](../SDU_Jinan_Campus_Film_Poster.jpg)

沿用上海交大《方寸交大》正片的电影语法，为山东大学两座校园各做一支 **45.0 秒独立成片**：真实模型航拍环绕、2:1 宽银幕、原创配乐、动态蓝图片头、逐镜中英字幕、片尾海报落版；**两支都不是 FPV**，没有穿越机式自由飞行，全部是平滑的航拍/滑翔/升降镜头。

> **v2 更新（2026-12-17）**：首版 v1 为缩短时间仅用 12 TAA samples，EEVEE 的阴影/Fast-GI 随机采样未收敛，导致移动镜头中墙面/檐口出现逐帧跳动的细碎噪点（用户反馈的“建筑闪烁”）。现已用与静帧相同的 **64 TAA samples** 重渲全部 2×870 个 3D 镜头帧并重新合成/编码；运镜、字幕、配乐、片头片尾设计不变。底层原因、旧/新放大对照与验证记录见 [qa/flicker_diagnosis.md](qa/flicker_diagnosis.md)，下面哈希为 **v2**；v1 哈希已作废。

| 正片 | 影片下载 | 片长 / 规格 | 大小 | SHA-256（前 12 位） |
|---|---|---|---|---|
| **青岛校区《向海而书》**<br>A CAMPUS BY THE SEA | `SDU_Qingdao_Campus_Film_1080p.mp4`（100.2 MiB，Releases 发布资产，见 [../RELEASES.md](../RELEASES.md)） · [film/qingdao/](qingdao/)<br>[海报](../SDU_Qingdao_Campus_Film_Poster.jpg) · [成片总览](qingdao/composed_contact.jpg) | 45.000 s · 1080 帧 · 24fps<br>1920×1080 · H.264 High@L4.2 | 105,058,677 B<br>~100.2 MiB | `d7b0b1e66aa5` |
| **济南中心校区《钟鸣泉城》**<br>THE BELL OF JINAN | [SDU_Jinan_Campus_Film_1080p.mp4](https://github.com/JunbiaoXue/SDU-Campuses/releases/download/v1.0.0/SDU_Jinan_Campus_Film_1080p.mp4) · [film/jinan/](jinan/)<br>[海报](../SDU_Jinan_Campus_Film_Poster.jpg) · [成片总览](jinan/composed_contact.jpg) | 45.000 s · 1080 帧 · 24fps<br>1920×1080 · H.264 High@L4.2 | 94,875,919 B<br>~90.5 MiB | `8e0ba7de99bf` |

共同规格：H.264 High@L4.2 / yuv420p / BT.709 limited，24.000 fps，1080 帧；AAC-LC 48kHz stereo ~256k；`-movflags +faststart`；响度 **−15.0 LUFS**，青岛 LRA 4.9 LU / true peak −3.2 dBFS，济南 LRA 4.2 LU / true peak −3.6 dBFS；全片 ffmpeg 解码 **0 错误**。完整哈希、码率与校验见 [qa/final_qa.json](qa/final_qa.json) 和 [../SHA256SUMS.txt](https://github.com/JunbiaoXue/SDU-Campuses/releases/download/v1.0.0/SHA256SUMS.txt)。

> 两片同属 **《山海之间 / BETWEEN MOUNTAIN AND SEA》** 系列，可独立观看，也可连看：先青岛的海与红瓦，再济南的钟与书页。
> 建议用 QuickTime / IINA / VLC 全屏播放（保持 16:9，图中自带 2:1 电影边条与 HUD；声音约 −15 LUFS 的流媒体标准响度）。

---

## 1. 片 A · 青岛《向海而书》45.0s

**主视觉**：深海蓝绿 → 日落金 → 红陶瓦。动效蓝图来自真实 OSM 几何：边界 way 548364981、51 栋建筑足迹、140 条道路、3 处水系、7 片绿地与图书馆/博物馆/体育馆 3 个地标点。片头从潮水与等深线中揭示标题；片尾「一校两城 · 山海相望」落版。

| 全局帧 | 时间 | 镜头 | 画面 / 字幕 |
|---|---|---|---|
| 00000–00119 | 0.0–5.0 s | **片头** | 《山海之间》slate → **向海而书 / A CAMPUS BY THE SEA** + 青岛校区蓝图、51/140/03/07 数据栏、等深线海潮 |
| 00120–00209 | 5.0–8.75 s | 01 序 · PROLOGUE | 从 OSM 全景俯近：山海之间，学府初现 / *A university written between mountain and sea* |
| 00210–00299 | 8.75–12.5 s | 02 西门 · 山海之门 | 穿过双石塔与金铜“山东大学”，中轴正对红瓦图书馆；镜头 push-in |
| 00300–00419 | 12.5–17.5 s | 03 图书馆 · 红瓦上的光 | 暖象牙石材 12 层与红陶瓦四坡环屋顶、采光顶；环绕下降 hero |
| 00420–00509 | 17.5–21.25 s | 04 博物馆 · 鼎承古今 | 白墙“鼎腹/鼎足”、四角竹简铜板、双耳环与深蓝幕窗 |
| 00510–00599 | 21.25–25.0 s | 05 综合体育馆 · 碧波帆影 | 从“碧波”水池与白帆雕塑起飞，绕行银白月牙帆屋盖 |
| 00600–00689 | 25.0–28.75 s | 06 会文广场 · 双楼对望 | 会文北楼/南楼轴线推近：喷泉、日晷铺装与春花坛 |
| 00690–00779 | 28.75–32.5 s | 07 华岗苑·振声苑 · 红瓦院落 | 掠过四翼围合院落与红陶瓦坡顶、灰瓦脊、瓦垄、内院花木 |
| 00780–00869 | 32.5–36.25 s | 08 凤凰居 · 红瓦生活区 | U 形三翼红瓦宿舍/专家公寓/曦园生活区斜俯瞰 |
| 00870–00989 | 36.25–41.25 s | 09 终章 · 向海而书 | 图书馆近景升空拉远 → 全校园航拍揭示；字幕 + 系列落款 |
| 00990–01079 | 41.25–45.0 s | **片尾** | 深墨蓝海平面蓝图 + **向海而书** 海报落版，一校两城·山海相望 |

**原创配乐**（[qingdao/audio/notes.md](qingdao/audio/notes.md)）：D 大调，96 BPM / 72 拍，48kHz 24-bit stereo，45.000s，−15.0 LUFS，true peak −3.17 dBFS。
系列 5 音动机 A–B–D–E–D；钢琴主题「向海」+ 竖琴、暖弦、木笛、圆号、钟琴、合唱与海潮 air；S05 帆影段木笛/水珠，S09 圆号主题+合唱大升华收束 Dmaj9。28+ 原创合成声部，无采样。

## 2. 片 B · 济南《钟鸣泉城》45.0s

**主视觉**：墨黑 → 暖象牙 → 山大红 / 铜金。动效蓝图：边界 way 31734968、95 栋建筑足迹、78 条校内道路、4 处泉池、25 片绿地；一只 **60 刻度钟盘/对位指针** + 同心泉纹 + 南门→大成广场→知新楼→体育场轴线上的流动光珠。片头铜钟敲响；片尾「山高水长」余晖落版。

| 全局帧 | 时间 | 镜头 | 画面 / 字幕 |
|---|---|---|---|
| 00000–00119 | 0.0–5.0 s | **片头** | 《山海之间》slate → **钟鸣泉城 / THE BELL OF JINAN** + 济南中心校区蓝图、95/78/04/25 数据栏、钟盘与泉纹 |
| 00120–00209 | 5.0–8.75 s | 01 序 · PROLOGUE | 中心校区航拍下降：山海之间，钟声初鸣 / *A bell answers the spring city* |
| 00210–00299 | 8.75–12.5 s | 02 正南门 · 怀抱 | 从城市上空越过南门双塔柱廊，沿水轴望向图书馆与知新楼 |
| 00300–00419 | 12.5–17.5 s | 03 大成广场 · 水木相映 | 沿水镜、喷泉与林荫轴低空前推，直抵文理图书馆/知新楼 |
| 00420–00509 | 17.5–21.25 s | 04 文理图书馆 · 大城之书 | 白/浅灰石材、玻璃巨构门廊、馆名与屋顶天窗，绕飞到正立面 |
| 00510–00599 | 21.25–25.0 s | 05 知新楼 · 钟鸣泉城 | 139.1m 白色塔楼与 B/C 翼：从南向上环绕、升到钟塔/百叶冠层 |
| 00600–00689 | 25.0–28.75 s | 06 文渊林 · 法桐隧道 | 树干与透光树冠下的低机位滑行，林下暖光/石桌凳/木长廊（调色提亮） |
| 00690–00779 | 28.75–32.5 s | 07 体育场 · 刀片体育馆 | 绿茵跑道 + 深灰合金叠板/斜挑刀片鳍/锯齿冠的体育馆俯瞰 |
| 00780–00869 | 32.5–36.25 s | 08 稷下广场 · 智泉叠水 | 三级叠水、智泉、齐文化墙/玉璧雕塑与十圣石广场 |
| 00870–00989 | 36.25–41.25 s | 09 终章 · 山高水长 | 从校园上空拉远，知新楼与整座中心校区收于画中；字幕 + 系列落款 |
| 00990–01079 | 41.25–45.0 s | **片尾** | 墨黑/铜金蓝图 + **钟鸣泉城** 海报落版，一校两城·山海相望 |

**原创配乐**（[jinan/audio/notes.md](jinan/audio/notes.md)）：F 大调，96 BPM / 72 拍，48kHz 24-bit stereo，45.000s，−15.0 LUFS，true peak −3.617 dBFS。
系列 5 音签名动机 C–D–F–G–F（开场青铜钟）；主题「山高水长」；青铜钟群/圆号/弦乐/钢琴/木笛/水滴/钟琴/合唱；S05 知新楼处大 impact + 铜钟群 + 铜管，S09 全奏收束 Fmaj9。30+ 原创合成声部，含 11 分音非谐青铜钟，无采样。

---

## 3. 制作流程与复现

```
SDU-Campuses/film/
├─ SDU_Qingdao_Campus_Film_1080p.mp4 / SDU_Jinan_Campus_Film_1080p.mp4  见 GitHub Releases
├─ qingdao_film.py · jinan_film.py    # 18 个运镜函数（轨迹、look-at、lens、roll）+ 45s 帧时间表
├─ common/film_lib.py                 # 平滑曲线/球面 orbit/Blender 读取与渲染
├─ common/timeline.json               # 两片镜头/字幕/时间/坐标的唯一事实源
├─ qingdao/ · jinan/                 # audio/, composed_contact.jpg, hero_still_*.jpg
├─ motion/make_motion.py              # 420 帧动态片头/片尾（真实 OSM 蓝图、钟盘、海潮/泉纹、标题、落版）
├─ motion/graphics_contact.jpg · motion_notes.md
├─ post/post.py · post_utils_sdu.py · post_notes.md · encode.sh
├─ post/post_contact_{qingdao,jinan,both}.jpg   # 终审总览
└─ qa/final_qa.json · {city}_final_renders_contact.jpg · {city}_transitions.jpg
```

| 阶段 | 产出 | 说明 |
|---|---|---|
| ① 3D 运镜渲染 | `{city}/renders/000120…000989.png`（870 帧×2，原生 **1920×960**） | Blender 5.2 EEVEE **64 TAA samples（v2）**；`qingdao_film.py`/`jinan_film.py` + `common/film_lib.py`；逐帧相机解析 pose，源模型只读，不改 `SDU-Campuses/{Qingdao,Jinan}` |
| ② 原创配乐 | `{city}/audio/score.wav` + `score.py` + `analysis.json` + `notes.md` | 48kHz / 24-bit stereo / 45.000s；96 BPM；与 5.0/8.75/12.5/17.5/21.25/25.0/28.75/32.5/36.25/41.25s 切点对齐 |
| ③ 动态片头/片尾 | `{city}/graphics_frames/00000–00119 + 00990–01079`（各 210 帧，1920×1080 RGB PNG） | `motion/make_motion.py`；footer 有 NORTH / METRIC 的无缺字修正版；最终 17:28–29 写入后被 post 重新读取合成/编码 |
| ④ 包装/字幕/调色 | `{city}/composed/00000…01079.jpg`（1920×1080 q95 4:4:4） | `post/post.py --render --workers 6 --strict`；上下 60px 电影条、城色 HUD、进度刻度、逐镜中英双语字幕、淡入淡出/切点 breath、调色/颗粒/暗角；文渊林镜单独提亮 |
| ⑤ 编码 | 顶层 `SDU_*_Campus_Film_1080p.mp4` | `post/encode.sh qingdao jinan`：libx264 High@L4.2 crf16 slow + AAC-LC 256k 48k stereo + faststart；片名元数据；ffmpeg 9.0.1 |
| ⑥ QA | [qa/final_qa.json](qa/final_qa.json) | 完整帧数、分辨率、码流、响度、解码、hash、文件清单 |

**重新生成**（从 workspace 根目录；本机 Blender 路径为 `/Applications/Blender.app/Contents/MacOS/Blender`）：

```bash
cd SDU-Campuses/film
B=/Applications/Blender.app/Contents/MacOS/Blender
SDU_FILM_SAMPLES=64 $B -b --factory-startup --python qingdao_film.py -- --render  # 2×870 帧；本机单进程约40分钟
SDU_FILM_SAMPLES=64 $B -b --factory-startup --python jinan_film.py  -- --render   # 约45分钟；不要两个 EEVEE 64spp 同时抢 GPU
python3 qingdao/audio/score.py && python3 jinan/audio/score.py     # 若需重做配乐（见各 audio/notes.md）
python3 motion/make_motion.py --mode all --workers 4             # 420 帧动态图形+contact
python3 post/post.py --render --workers 6 --strict               # 2160 帧 packed 1080p
(cd post && ./encode.sh qingdao jinan)                           # 两片最终 MP4
```

> **为交付体积**：逐帧中间产物 `film/{city}/renders`（1920×960 PNG，共~4GB）、`graphics_frames`（1920×1080 PNG，~1GB）、`composed`（1920×1080 JPEG，~1.6GB）在最终 v2 QA/编码校验后已清理；脚本、片头/片尾源脚本、音频、总览、放大对照与最终成片均保留。按上面命令可由 `film/qingdao_film.py`/`jinan_film.py` 完整重建。`film/qa/{city}_final_renders_contact.jpg`、`{city}_transitions.jpg` 为 v2 抽检；`flicker_12spp_vs_64spp.jpg` 为旧 12 spp / 新 64 spp 相同镜头相邻帧的放大对照。
> 仓库保留成片总览，省略 82 张单独审阅样帧。完成渲染后，在 `film/post/` 执行 `python3 post.py --preview --workers 4` 可重新生成。
> 另见 [../README.md](../README.md)（模型、可步入漫游与整体交付）和 [../QA/final_summary.json](../QA/final_summary.json)。

**制作署名**：模型/场景为山东大学青岛校区与济南中心校区数字沙盘（OSM 底图 © OpenStreetMap contributors, ODbL 1.0；地标是依据公开资料的风格化再创作、非官方、非测绘）。两片是原创非官方校园电影：运镜与渲染由 lead 完成；配乐、动态片头片尾、后期包装分别由并行子任务制作；无外部视频、音乐或图片素材，字型为系统字体，成片数据驱动、可重跑。**本系列没有 FPV 版本。**
