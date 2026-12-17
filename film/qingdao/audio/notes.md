# 青岛篇《向海而书》A CAMPUS BY THE SEA — 原创配乐说明

全片配乐由 [`score.py`](score.py) 程序化合成（NumPy/SciPy，固定种子 20261216，无采样、无外部素材、无版权问题）。重跑：

```bash
cd SDU-Campuses/film/qingdao/audio
python3 score.py     # 约 1 分钟；重写 score.wav 与 analysis.json
```

## 1. 规格与实测

| 项目 | 实测 |
| --- | --- |
| 交付 | `score.wav`、`score.py`、`notes.md`、`analysis.json` |
| 格式 | 48,000 Hz · 2ch stereo · PCM 24-bit LE (`pcm_s24le`) |
| 采样点 / 时长 | **2,160,000 samples = 45.000000 s**（ffprobe `duration=45.000000`，24 fps = 1080 帧） |
| 速度 / 网格 | 96 BPM · 4/4 · 72 拍 · 1 拍 = 0.625 s = 30,000 samples = 15 帧 |
| 采样峰值 / 真峰值 | **−3.17 dBFS / −3.17 dBTP**（4× 过采样与 ffmpeg ebur128 一致） |
| 整体 RMS | **−16.82 dBFS**（crest 13.65 dB） |
| 响度 | **−15.0 LUFS**（ffmpeg ebur128 与脚本内 BS.1770 门控实现一致），LRA **4.9 LU** |
| 立体声 | L/R 相关 0.68 |
| 结尾 | 43.55 → 44.42 s raised-cosine 渐隐；**44.45 → 45.00 s 为精确数字静音**（最后非零采样 44.419 s） |
| 母带 | 24 Hz HP → −15.0 LUFS 归一 → tanh 软饱和（drive 1.08）→ 再归一 → 5 ms look-ahead 峰值限幅器（ceiling 0.83 ≈ −1.62 dBFS）备用；本次限幅器 **0 次触发**，无削波 |

> 工程上目标真峰值 ≤ −1.5 dBTP；成品 −3.17 dBTP，余量充足，响度正落在 −15.0 LUFS。

## 2. 动机与和声（D 大调）

- **系列「山海」签名动机**（5–6–1–2–1）：在青岛篇为 **A4–B4–D5–E5–D5**，五声性（D E F# A B），先上行后回落，像"山—海"的轮廓。出现在 Intro 钢琴、S01 起句、S03/S09 主题前半，S11 尾部回到它。
- **青岛主主题「向海」**（8 拍）：
  `A4(1) B4(.5) D5(.5) E5(1) D5(1) | F#5(1) E5(.5) D5(.5) B4(1) A4(1)`
  —— 4 拍动机 + 高扬后回落到主音；在 S03、S09 由钢琴/圆号+钢琴全奏，终章再以八度/合唱展开；S01、S05–S08 使用同一动机的旋律化变奏（非整段复制）。所有音符均落在 D 大调五声骨架内，对全片所有和弦协和。
- **和弦时间表**（拍；每个切点都是和弦变换点）：

| 拍 | 和弦 | 拍 | 和弦 |
| --- | --- | --- | --- |
| 8–11 | Dadd9 | 11–14 | Bm9 |
| 14–17 | Gadd9 | 17–20 | Aadd9 |
| 20–24 | Bm9 | 24–28 | Gadd9 |
| 28–31 | Em9 | 31–34 | Aadd9 |
| 34–37 | Bm9 | 37–40 | Gadd9 |
| 40–43 | Dadd9 | 43–46 | Gadd9 |
| 46–49 | Em9 | 49–52 | Aadd9 |
| 52–55 | Bm9 | 55–58 | Gadd9 |
| 58–60 | Gadd9 | 60–62 | Aadd9 |
| 62–64 | Bm9 | 64–66 | Aadd9 |
| 66–72 | **Dmaj9**（D F# A C# E） | | |

> 注：终曲解决和弦为 **Dmaj9**（声部 `D3 A3 F#4 C#5 E5`）。S01 之前 0–8 拍为 D 空五度 / dsus2 氛围（D–A–D–E–A）。

## 3. 分段与配器

| 段 | 帧@24fps | 秒 | 拍 | 和弦 | 声音设计 / 画面联动 |
| --- | --- | --- | --- | --- | --- |
| INTRO | 0–120 | 0–5.000 | 0–8 | D pedal / Dsus2 | 低通 saw ensemble drone（D A D E A）、海潮空气噪声（带慢涌 0.17/0.335 Hz 频段调制）、玻璃星点、钢琴轻奏动机轮廓；2–7 拍软心跳（每拍 lub-dub 渐强）；铃音式 impact 无鼓；riser 2.4 s 指向 5.0；5.0 释放 |
| S01 | 120–210 | 5.000–8.750 | 8–14 | Dadd9 → Bm9 | **第一下明确 impact**（sub boom + 软 crash + 轻 braam）；暖 pad + sub 进入；钢琴 8 分分解 + 钢琴/木笛主题起句；软 kick 四拍 + 心跳退场 |
| S02 | 210–300 | 8.750–12.500 | 14–20 | Gadd9 → Aadd9 | 西门「山海之门」：圆号主题（D–E–F#–A–F#–E–F#–A–F#）开阔温暖；圆号主奏 + 钢琴 8 分分解；软 kick、8 分 closed hat；弦乐亮度渐开 |
| S03 | 300–420 | 12.500–17.500 | 20–28 | Bm9 → Gadd9 | 红瓦图书馆：**主主题 T 钢琴全奏 + 高八度玻璃钟琴**；16 分竖琴琶音流动；16 分 hat + 软 clap 入场；透亮 |
| S04 | 420–510 | 17.500–21.250 | 28–34 | Em9 → Aadd9 | 鼎形博物馆：圆号庄重主题（B–A–G–F#–E–F#）；弦乐转暗（Em9 小调色彩）；pad 低通更闭 |
| S05 | 510–600 | 21.250–25.000 | 34–40 | Bm9 → Gadd9 | 帆影体育馆：木笛轻盈上行旋律 + 高八度钟琴；16 分竖琴琶音 + 三角水珠 glints；铜管和弦极轻铺底；空气感回升 |
| S06 | 600–690 | 25.000–28.750 | 40–46 | Dadd9 → Gadd9 | 会文广场「双楼对望」：**鼓减半**（kick 只在 40/42/44 拍，41/43/45 改为 rim），无 clap；木笛前半句、钢琴后半句对答；温暖疏朗 |
| S07 | 690–780 | 28.750–32.500 | 46–52 | Em9 → Aadd9 | 红瓦院落：钢琴回旋旋律 + 16 分钢琴/竖琴对位，节奏回归、逐渐蓄能 |
| S08 | 780–870 | 32.500–36.250 | 52–58 | Bm9 → Gadd9 | 凤凰居：木笛与钢琴主题变奏（B–D–E–F#–A…），织体转向向上；shaker/hat 16 分；渐强至终章 |
| S09 | 870–990 | 36.250–41.250 | 58–66 | Gadd9 → Aadd9 → Bm9 → Aadd9 | **终章「向海而书」全片高潮**：大 impact、满编圆号主题（+ 低八度）、钢琴/高八度钟琴叠层、合唱式 formant pad + halo、铜管和弦 4 个、钢琴 16 分 + 竖琴 16 分 + 钢琴对位，重 kick/全 snare、16 分 hat/shaker、snare roll 推入 66 |
| END | 990–1080 | 41.250–45.000 | 66–72 | Dmaj9 | 落版解决：第三下柔和 impact（鼓停）、Dmaj9 pad + 高 halo + 合唱 + 圆号长音；钢琴尾句 F#–E–D–B–A–D、玻璃钟琴回声、Dmaj9 竖琴滚奏；43.55 起渐隐，44.45 后静音 |

分段实测（母带后）：

| 段 | RMS dBFS | peak dBFS | K-level |
| --- | ---: | ---: | ---: |
| INTRO | −21.57 | −9.14 | −20.02 |
| S01 | −17.29 | −5.39 | −15.75 |
| S02 | −15.88 | −3.87 | −14.18 |
| S03 | −17.26 | −5.71 | −15.82 |
| S04 | −16.39 | −5.54 | −14.78 |
| S05 | −16.32 | −4.98 | −14.52 |
| S06 | −18.23 | −5.28 | −16.80 |
| S07 | −17.28 | −5.63 | −15.79 |
| S08 | −17.14 | −4.74 | −15.59 |
| S09 | **−13.94** | −3.25 | −12.09 |
| END | −17.53 | −3.17 | −15.50 |

## 4. 音轨 / 混音

共 **28+ 层**（按 8 个 stem 组）：sub bass、8 分/16 分 bass pulse、20 声部 detuned-saw 弦乐 pad（暗/亮两路低通按段落混合 1050→4300 Hz + chorus）、高音 halo pad、formant 合唱 pad（终章/片尾）、felt piano 旋律 + arpeggio、加法拨弦竖琴 arpeggio、木笛（气声正弦）、圆号/铜管（加法 brass_note）、玻璃钟琴/星光、软 kick（soft/heavy）、心跳、clap/snare、rim、closed/open hat、shaker、snare roll、impact boom + crash + braam-lite、6 个噪声 riser、10 个反向 whoosh、带慢涌的海潮空气噪声、随机高音 sparkle grains、水滴 glints。

- **侧链**：kick 驱动 135 ms 释放 duck；pad 0.25、sub 0.37、bass pulse 0.50、halo/choir 0.15。S06 kick 减半时自动变稀。
- **延迟**：3/16 音符 = 0.46875 s 的 ping-pong delay（反馈 0.46、6 次、逐次 3.6 kHz 低通、HP 220 Hz），送入 hall 30%；发送来自 piano/arp/lead/钟琴。
- **混响**：两个合成 IR 卷积（fftconvolve）——Hall RT60 3.0 s / 3.9 s / HP 190 / LP 6.5 kHz；Plate RT60 1.05 s / HP 260 / LP 8.5 kHz。pad 与 choir 湿声最多，drums 只进少量 plate。所有 reverb send 均高通（180/260 Hz）避免低频浑浊。
- **声像/频段**：sub 与 bass pulse 严格中置；pad 4 路 detune 宽铺（±0.82）；钢琴/竖琴左右交替；真实峰与响度见上。主垫/竖琴/钢琴/木笛低通，全部 >10 kHz 衰减；无硬削波。
- **母带**：见第 1 节；`analysis.json` 记录 master 结果、逐段电平、ffprobe 与 ebur128。

## 5. 同步点（帧@24fps）

| 帧 | 秒 | 拍 | 事件 |
| --- | --- | --- | --- |
| 120 | 5.000 | 8 | 第一下明确起势（impact + Dadd9 和声/钢琴/圆号主题/软 kick 进入） |
| 210 | 8.750 | 14 | 西门切镜（Gadd9、圆号主题起） |
| 300 | 12.500 | 20 | 图书馆切镜（Bm9、钢琴 T + 竖琴 16 分） |
| 420 | 17.500 | 28 | 博物馆切镜（Em9、圆号庄重、pad 变暗、轻 impact） |
| 510 | 21.250 | 34 | 体育馆切镜（Bm9、木笛+钟琴上行、竖琴 16 分） |
| 600 | 25.000 | 40 | 会文广场切镜（Dadd9；鼓减半、rim、对答） |
| 690 | 28.750 | 46 | 红瓦院落切镜（Em9；钢琴/竖琴回归） |
| 780 | 32.500 | 52 | 凤凰居切镜（Bm9；木笛+钢琴渐强） |
| 870 | 36.250 | 58 | **终章切镜**：Gadd9、最大 impact、全编进入 |
| 990 | 41.250 | 66 | **片尾落版**：Dmaj9 解决、鼓停、合唱/钟琴/钢琴尾句 |

结尾：43.55 s 开始渐隐，**44.45 s 起 0.55 s 数字静音**。全片所有和弦变换与 impact/riser 峰值都落在整拍整帧上。

## 6. 自检命令

```bash
ffprobe -v error -select_streams a:0 -show_entries stream=codec_name,sample_rate,channels,bits_per_sample,duration -of default=nw=1 score.wav
ffmpeg -hide_banner -nostats -i score.wav -filter_complex ebur128=peak=true -f null - 2>&1 | tail -15
```

`analysis.json` 保存逐段 RMS / 峰值 / K-level、ffprobe、ebur128、master 参数。
