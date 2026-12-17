# 闪烁问题诊断与 v2 修复记录

## 现象

2026-12-16 首次交付的 `SDU_Qingdao_Campus_Film_1080p.mp4` / `SDU_Jinan_Campus_Film_1080p.mp4`（v1）在镜头运动中，一些大面积建筑立面、屋檐下阴影和屋面细节会出现逐帧随机跳动的细碎斑点（用户反馈“很多帧很多建筑都在闪烁”）。压缩后的 contact sheet/静帧预览不容易看出，连续播放与放大后才显著。

## 根因：12 TAA samples 的 EEVEE 随机采样噪声，不是几何 z-fighting

- v1 的 3D 渲染脚本 `film/common/film_lib.py` 为了压短约 16 分钟的渲染时间，在 `--render` 时把 `scene.eevee.taa_render_samples` 从静帧和场景默认的 48–64 降到了 **12**。
- 这组场景启用了 EEVEE 的 `use_fast_gi=True`（Fast GI, GLOBAL_ILLUMINATION, quality 0.25, ray_count 2, step_count 8）、`use_shadows=True`（shadow_ray_count 1）与 TAA jitter。EEVEE 在每一帧用随机的 sub-pixel/阴影/GI 采样再靠 TAA 累积；**12 个样本不足以收敛**，残留在阴影接触区、石材/玻璃交界、大面积浅色墙面上的随机噪声每帧重新抽样，就表现为“闪烁/沙沙的颗粒在跳”。
- 与几何无关：模型没有共面重叠的新增几何；静帧（同一场景、同一相机、64 samples）干净。也不是视频压缩本身的问题；H.264 只是把随机噪声进一步抹成块状颗粒，倍率增加后更明显。
- 这是首版为了渲染时间的取舍失误；静帧质量检查无法发现“帧与帧之间的随机噪声”，向用户致歉。

## 证据（已保留在 `film/qa/`）

`flicker_12spp_vs_64spp.jpg`：同一镜头（青岛 q03 图书馆）相邻 4 帧、同一立面/屋面区域放大对照：

- **BEFORE**（v1 12 samples，从旧成片抽帧）：浅色墙面上有密集的亮暗斑点，檐口阴影和屋面瓦缝在相邻帧之间跳变；
- **AFTER**（同一相机路径的 64 samples 测试帧）：相同区域的斑点消失，边界/阴影收敛为稳定的细裂纹理。

同一小区域、4 个相邻帧的简单 temporal 对比（裁剪后 650×260 像素，平均绝对灰度差）：
旧 12 sample final 成片抽帧为约 3.3–6.8 灰阶（还叠加相机运动/后期颗粒）；64 sample 测试 raw 的对应前 3 对相邻帧降到约 0.13–0.35，只有第 3→4 帧因该时段镜头运动/遮挡变化仍有约 2.8（旧版对应为 4.2–6.6）。 
（旧版帧取自旧 H.264 成片并已做后期，新版 raw 为无后期合成；数值用于说明随机噪声幅度，不作画质绝对评分。最终 v2 成片仍会叠加统一的轻微胶片颗粒和后期调色。）

## 修复（v2 重制）

1. `film/common/film_lib.py` 的 `--render` 分支改为读取 `SDU_FILM_SAMPLES`，**默认 64**，并打印 `RENDER_SAMPLES 64 (TAA, EEVEE)` 到 `render_64s.log`；相机轨迹、分辨率 1920×960、材质、灯光、帧时间表完全不变。
2. 重渲全部 870 帧×2 的 3D 镜头（`film/{qingdao,jinan}/renders`，每帧 1920×960 PNG），与 static QA 使用的 64-sample 质量一致。
3. 用同一 `film/motion/make_motion.py` 重建 420 帧片头/片尾，重新跑 `film/post/post.py --render` 合成 1080p 包装，再 `film/post/encode.sh` 编码最终 MP4；所有镜头/时间/字幕/配乐/片头片尾文案不改。
4. `film/qa/final_qa.json` 与顶层 `SHA256SUMS.txt` 的成片哈希已按 v2 更新；旧 v1 哈希作废。

## 为什么不用“后期降噪”直接补？

时域降噪只能把旧版明显的随机斑点抹糊，容易拖影、抹掉瓦缝/文字；根因是采样不足。重渲 64 samples 从源头收敛，保留真实细节。v2 输出仍用同样 H.264 CRF16 高质量编码。

## 后续避免

- 对带 TAA 随机采样的移动镜头至少用与静帧相同的 64 samples；不要为缩短时间把 `taa_render_samples` 降到十几。
- 验收必须看**连续帧**（至少抽一段相邻帧放大或做 temporal residual），不能只看 contact sheet 静帧/每隔 20–40 帧的抽检。
- 如需保留 EEVEE 快速预览，可以把固有名 camera 的定机位静帧用低 samples；成片运动镜头不要。


## v2 交付实测（2026-12-17 10:48）

- 最终重新编码的顶层 MP4（同名覆盖）：
  - 青岛《向海而书》v2：105,058,677 B，SHA-256 `d7b0b1e66aa54f8d1e839b404575e6536ec6afdea2b01008fc4c26db6698cd1a`，18.41 Mb/s 视频，−15.0 LUFS / −3.2 dBFS；
  - 济南《钟鸣泉城》v2：94,875,919 B，SHA-256 `8e0ba7de99bf61af937a310ced90c16ef80766938820993515b27881ffc06c07`，16.60 Mb/s 视频，−15.0 LUFS / −3.6 dBFS。
  - 两片均 1920×1080 / H.264 High@L4.2 / yuv420p / BT.709 tv / 24fps / 1080 帧 / 45.000s，AAC-LC 48k stereo；全片解码 0 错误。
- 旧 v1 哈希（`ba121377…a607` / `fd1ca297…6e2`）已作废，顶层同名文件、`film/qa/final_qa.json` 与 `SHA256SUMS.txt` 均已更新。
- 由于随机噪声不再占用码率，v2 文件反而更小（青岛 115.6→105.1 MB；济南 104.0→94.9 MB），仍为 libx264 CRF16 slow。
