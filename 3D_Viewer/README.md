# 山东大学校园 3D · 山海之间
### SDU Campus Atlas — a fully offline, mouse-driven 3D viewer for the Qingdao & Jinan Central campuses

两座已导出的山东大学校园 GLB（真实几何 + PBR 材质 + 几何节点树实例）的离线网页查看器：
**全屏 WebGL、左键拖动旋转、右键 / Shift+左键平移、滚轮缩放、双击聚焦**，双校区一键切换，
观景台收录原 Blender 命名相机机位。**无需安装 Blender / Node / Python，无需联网。**

---

## 1. 启动

[在线体验](https://junbiaoxue.github.io/SDU-Campuses/) · [离线 HTML](https://github.com/JunbiaoXue/SDU-Campuses/releases/download/v1.0.0/SDU_Campus_3D_Viewer.html) · [源码运行与打包](../README.md#本地开发--local-development)

下载离线 HTML 后可双击打开。源码目录的 `index.html` 需要通过本地 HTTP 服务访问。macOS 根目录启动器优先打开同目录的离线版，找不到时自动调用 Python 3 启动本地服务。

以下为原始制作过程中的技术记录，测试数值和截图来自当时的环境。

## 2. 操作方式

| 输入 | 动作 |
|---|---|
| **左键拖动** / 单指拖动 | 绕当前观景目标旋转（带阻尼惯性） |
| **右键拖动** / **Shift + 左键拖动** / 双指拖动 | 平移观景目标（`screenSpacePanning`） |
| **滚轮** / 双指捏合 | 向目标推近 / 拉远（7 m – 4200 m） |
| **双击画面表面** | 聚焦到该点：目标吸附到鼠标下的建筑/地面，镜头拉近，进入自由视角 |
| **观景台芯片** | 平滑 tween 到该机位（约 1.05 s，ease-in-out），当前机位高亮 |
| **重置视角** / `R` | tween 回当前校区全景 `p01` |
| `1` / `2` | 切到青岛校区 / 济南中心校区（切校区自动回到该校区 `p01`） |
| `Space` | 开 / 关自动旋转（**默认关**；关闭时带阻尼缓停；拖动期间不抢控制） |
| `Esc` | 关闭帮助 / 性能浮层 |
| 右上 **性能 / 帮助 / 全屏** | 运行状态读数 / 键位与数据说明 / Fullscreen API |
| 观景台底部 **植被** 开关 | 隐藏 / 显示全部树实例（默认显示） |

细节：
- 初始载入后**不会**自动演示、自动漫游或自动旋转；用户一拖动/滚轮，芯片高亮即可清除为「自由视角」。
- 键盘快捷键在文本输入、勾选框、对话框打开时不会抢键；按钮鼠标点击后会自动失焦，方便接着按 `Space` / `R`。
- 顶栏：`山海之间 / BETWEEN MOUNTAIN AND SEA`、`山东大学校园 3D`、两个校区 tab（青岛 `01 · QINGDAO / 向海而书`，济南 `02 · JINAN / 钟鸣泉城`）。
- 观景台（左上）：当前校区标题、向海而书 / 钟鸣泉城小标、地点与坐标（来自影片海报：青岛 36.3656° N · 120.6820° E；济南 36.6760° N · 117.0543° E）、`1 unit = 1 m`、景数、机位列表、控制按钮。
- 主题色：青岛 **海玻璃青 + 金**；济南 **铜金 + 山大红点缀**（`body[data-campus]` 切换 CSS 变量）。字体全部用系统字体（苹方 / 宋体 / 系统等宽），无外链字体、无图片请求、无 CDN。
- 窄屏（≤820px）：顶栏双行、观景台变为底部可横向滑动的机位条。触屏手势由 OrbitControls 的 `touches`（单指旋转 / 双指缩放平移）提供。

---

## 3. 双校区与观景台

`presets.json` 的 `position / target / fov` 直接用于相机：

- **相机位置、FOV** 与原值完全一致；`fov` 作为 Three.js 垂直 FOV（由相机 `lens` 与 16:9 片门反推，1440×900 下即原机位高度视野）。
- **中心射线不变**：`target` 在加载后从相机沿原 `target` 方向向模型（非植被）raycast，取第一个命中点作为 OrbitControls 的 pivot。pivot 始终在原中心射线上，所以截图构图与原 `target` **逐像素一致**，但拖动时绕的是画面中央的地标，而不是地底/远处。
- 双击聚焦也做 raycast（只对非植被网格，避免大量树实例拖慢点击）；点在天空则取地面 y=0。

### 青岛校区 · 向海而书（10 景）

| # | 芯片 label | 原 Blender 相机 | lens | 校正后目标距离 |
|---|---|---|---|---:|
| 01 | 校园全景 | CAM_01_overview_校园航拍总览 | 29 | 1401.8 m |
| 02 | 图书馆 · 红瓦采光顶 | CAM_02_hero_图书馆_红瓦石材采光顶 | 36 | 211.3 m |
| 03 | 博物馆 · 鼎承古今 | CAM_03_博物馆_鼎形白墙蓝幕铜板 | 31 | 96.7 m |
| 04 | 综合体育馆 · 碧波帆影 | CAM_04_体育馆_碧波帆影月形屋盖 | 29 | 142.2 m |
| 05 | 西门 · 育贤轴线 | CAM_05_ground_西门育贤广场轴线 | 25 | 356.7 m |
| 06 | 育贤广场 · 东望图书馆 | CAM_06_ground_育贤广场东望图书馆 | 27 | 283.8 m |
| 07 | 会文广场 · 双楼对望 | CAM_07_会文广场_双楼对置 | 30 | 272.4 m |
| 08 | 华岗苑与振声苑 · 红瓦院落 | CAM_08_华岗苑振声苑_红瓦院落 | 36 | 267.2 m |
| 09 | 凤凰居 · 红瓦生活区 | CAM_09_凤凰居_红瓦生活区 | 33 | 388.6 m |
| 10 | 体育馆 · 帆影前广场 | CAM_10_体育馆_帆影与碧波前广场 | 25 | 114.2 m |

### 济南中心校区 · 钟鸣泉城（8 景）

| # | 芯片 label | 原 Blender 相机 | lens | 校正后目标距离 |
|---|---|---|---|---:|
| 01 | 校园全景 | CAM_01_overview_校园航拍总览 | 36 | 1249.9 m |
| 02 | 知新楼 · 钟塔 | CAM_02_hero_知新楼 | 30 | 282.5 m |
| 03 | 文理图书馆 · 大成广场 | CAM_03_图书馆_大成广场 | 42 | 152.2 m |
| 04 | 大成广场 · 人视轴线 | CAM_04_ground_大成广场人视 | 21 | 159.4 m |
| 05 | 文渊林 · 法桐隧道 | CAM_05_文渊林_法桐隧道 | 21 | 109.8 m |
| 06 | 体育场与刀片体育馆 | CAM_06_体育场与体育馆 | 32 | 277.8 m |
| 07 | 稷下广场 · 智泉叠水 | CAM_07_稷下广场 | 30 | 161.7 m |
| 08 | 邵逸夫科学馆 | CAM_08_邵逸夫科学馆 | 30 | 107.5 m |

> 全 18 景逐张截图在 `qa/presets/<campus>_pXX.png`；每个景的校验（位置/FOV 与 presets.json 一致、
> target 在原射线上）在 `qa/qa_local_result.json` 与 `qa/preset_alignment.json`。逐张目检结论见 §7。

---

## 4. 模型统计与渲染处理

### 4.1 实际 GLB 统计（读取器实测，不改文件）

| 指标 | 青岛校区 | 济南中心校区 |
|---|---:|---:|
| GLB 大小 | 26,900,688 B（26.9 MB） | 20,680,008 B（20.7 MB） |
| glTF 节点 | 3,263 | 959 |
| 网格对象（glTF meshes） | 105 | 142 |
| 材质 | 90 | 65 |
| 树实例节点（`GN Instance`，父级 `植被_*`） | 3,158（国槐 1049 / 法桐 994 / 银杏 585 / 另有 3 种 238、108、78 等） | 817（法桐 457 / 国槐 205 / 银杏 143 / 另有 12） |
| 去重网格三角面 | 497,578 | 399,805 |
| **场景有效三角面（含实例）** | **2,344,836** | **919,753** |
| 其中植被实例三角面 | 1,851,084（79.0%） | 522,254（56.8%） |
| 非植被静态三角面 | 493,752 | 397,499 |
| 合并后的 InstancedMesh 桶数 | **21**（7 种树 × 2–4 个材质 primitive） | **11**（4 种树 × 2–3 个材质） |
| 图像 / 贴图 / 动画 | 0 / 0 / 0 | 0 / 0 / 0 |

生成器：`Khronos glTF Blender I/O v5.2.39`（Blender 5.2），glTF 2.0，Y-up，1 unit = 1 m。
全部材质 `alphaMode = OPAQUE`、`doubleSided = true`，无贴图，仅 PBR 因子；少量自发光材质使用 `KHR_materials_emissive_strength`（路灯等，GLTFLoader r170 原生支持）。
`presets.json` 与两个 GLB 在本次工作中**完全未改动**。

### 4.2 树实例 InstancedMesh 优化（关键）

GLB 里每棵树是父空物体「植被_国槐_实例_1049株」下的一个 `GN Instance` 节点（GLTFLoader 会清洗成 `GN_Instance*`），
每棵由 2–4 个共享几何/材质的 Mesh primitive 组成。直接渲染约 9,000+ 次绘制调用。
`app.js → prepareCampus()` 在加载后：
1. 收集所有 `GN Instance` 节点（青岛 3,158 / 济南 817），按 `geometry.uuid + material.uuid` 分桶；
2. 用其世界矩阵生成每桶一个 `InstancedMesh`（青岛 21 / 济南 11 个），放进名为「植被 · 实例化」的 `Group`；
3. 从原层级移除散落的实例节点（保留 `植被_*` 空壳与材质/几何、变换不变，外观逐像素不变）；
4. 仅把非植被网格暴露给双击聚焦 raycast。

效果（1440×900，1440p 像素比 1）：青岛整景绘制调用约 **670 次**（未优化时 9,448 次），三角面约 2.28M；
隐藏植被后三角面降到约 **0.43M**（-79%）。济南静态建筑塑形更碎，约 1,175 次调用 / 0.92M 三角面。

### 4.3 光照与外观

- `WebGLRenderer`: antialias、alpha 透明 canvas（背后是 CSS 天空渐变：冷蓝 → 雾白，济南偏暖）、`ACESFilmicToneMapping`、exposure 0.98、输出 sRGB；像素比 `min(devicePixelRatio, 1.75)`。
- 光照：`HemisphereLight`（冷天光 / 暖地面反光，0.6）+ 暖色 `DirectionalLight` 太阳（2.0，方向约 x+640 / y+1150 / z+820）+ 冷色反向补光（0.22）。**不开启任何 shadow map / SSAO / 逐帧随机采样**，避免闪烁。
- 环境反射：自建**程序化日光天空等距柱状贴图**（256×128 Float DataTexture：天顶蓝 → 地平线雾白 → 暖灰地面，太阳亮斑与平行光方向对齐）经 `PMREMGenerator.fromEquirectangular` 预过滤后作为 `scene.environment`（intensity 0.55）。比室内 RoomEnvironment 更贴合户外；玻璃幕墙 / 铜板 / 金属得到天空与太阳的反射而非死黑。构建耗时在正常空载机器上很短（PMREM 只在启动时做一次）。
- 雾：`THREE.Fog(0xcbdde9, 1600, 8200)`，只对远景基底起空气透视作用。
- 材质：保留导出 PBR 因子与双面设置，仅在 `tuneMaterials()` 中做温和保护：`metalness > 0.9 → 0.9`，`roughness < 0.04 → 0.04`（防止镜面全黑/过锐），不重写 baseColor。
- 颜色分级：canvas 上一条 CSS `filter: saturate(1.18) contrast(1.04) brightness(1.04)`，让红瓦 / 草地 / 蓝玻璃在 ACES 下更清透；不改任何几何或源文件。
- 材质检查结论：未发现必须重写材质的异常建筑；青岛的铜绿、铜板与济南的铜金、玻璃都随 IBL 正常显色。所有面 `doubleSided` 是导出时的统一设置，保留了它（否则部分叶片/薄片可能背面消失），这对 GPU 填充率有一点额外开销。
- 初始加载后不抢控制；`controls.autoRotate` 仅在显式开启且未拖动时生效。

### 4.4 性能自适应

- `requestAnimationFrame` 持续循环，但**仅在需要时渲染**（OrbitControls 阻尼/自动旋转/tween/开关导致变化才重绘）。
- 帧率只在连续运动（自动旋转 / tween / 拖动）时以 0.7 s 窗口采样；`性能` 浮层实时显示帧率、绘制调用、本帧三角面、像素比、绘制分辨率、GPU 名称、植被三角面。
- 若连续低帧率（累计 > 2.6 s）且像素比 > 1：自动降到 1.0× 并 toast 提示；若已是 1.0× 还低：提示关闭「植被」。
- `植被` 开关只改 `Group.visible`，即时生效，无重建。

---

## 5. 故障排查

| 现象 | 原因 / 处理 |
|---|---|
| 双击 `index.html` 白屏 / 控制台 CORS 报错 | ES Module 不能被 `file://` 加载。请改用 `SDU_Campus_3D_Viewer.html`（单文件）或双击 `.command` / 起本地 HTTP 服务 |
| 页面显示「此浏览器无法启用 WebGL」 | 需要 WebGL 2。换新版 Chrome / Safari / Edge；在浏览器设置里打开「使用图形加速 / 硬件加速」；远程桌面 / 虚拟机可能无 GPU |
| 页面显示「校园模型没有成功载入」 | HTTP 版：确认 `models/` 里两个 `.glb`、`presets.json` 都在原位；单文件版：重新运行 `python3 make_standalone.py` 生成 |
| 转动很卡 / 帧率 < 24 | 先点 **植被** 关掉树实例（青岛少 185 万面）；保持窗口别过大或按 `性能` 看像素比是否已自动降低。集成显卡 / 软件渲染（无 Metal）会明显较慢，建议用带硬件加速的桌面 Chrome / Safari |
| 单文件首次打开要等几秒 | 需读入 64 MB HTML、base64 解码当前校区模型（约 27.6 MB / 36 MB 字符）并 `GLTFLoader.parse`；加载层有解码/解析进度。只解码当前校区，切到另一校区时再解码另一个（已加载的校区缓存在内存里，再切回瞬时） |
| 终端窗口一闪而过 | 可以关闭；它只是 `open` 文件。也可以直接 Finder 双击 HTML |
| Mac 上双击 `.command` 被拦截 | 右键 → 打开；或在 终端 `chmod +x` 后重试；也可直接双击 HTML（不经过终端） |
| 想看原始 Blender 名 | 把鼠标悬停在观景台芯片上，tooltip 显示 `CAM_xx_…` 原始相机名 |

兼容性：Chrome / Edge / Safari 16.4+ / Firefox 108+（HTTP 版依赖 importmap）；单文件版为普通 IIFE，仅需 WebGL2。
原版 QA 用的是 Playwright 自带的 Chrome for Testing（macOS arm64，headless，Metal ANGLE），详见原始测试记录。

---

## 6. 单文件版（standalone）实现与重建

`SDU_Campus_3D_Viewer.html`（64.15 MB）：
- `styles.css` 内联为 `<style>`；`presets.json` 与模型 id 映射内联为 `window.__SDU_STANDALONE__`。
- `app.js` + Three.js r170 + OrbitControls + GLTFLoader + BufferGeometryUtils 由 esbuild 打成 **单 IIFE**（约 656 kB，minified）内联。
- 两个 GLB 各自 base64 后放进 `<script type="application/octet-stream" id="glb-qingdao|glb-jinan">`（`textContent` 方式读取）。
- 启动只解码/解析青岛；解码按 4 MB 字符块（3 MB 字节）`atob` + 让出主线程，加载层可刷新进度；解码完立刻移除脚本节点释放 DOM 文本；随后 `GLTFLoader.parse(ArrayBuffer, '', onLoad, onError)`。
- 切到济南时才解码/解析第二个 GLB；切回青岛直接用内存缓存。双击聚焦、拖拽平移缩放、快捷键、性能/帮助层完全一致。
- **零网络请求**：file:// 测试里 `request` 计数为 1（仅 HTML 文档本身），无任何 XHR/fetch/字体/图片请求。
- 重建（改了 app.js / styles.css / index.html / presets.json / 模型后）：

```bash
cd SDU-Campuses/3D_Viewer
python3 make_standalone.py
# 在仓库根目录执行 npm install --no-save esbuild@0.28.2
# 构建机需要 Node 生态里的 esbuild，产物 HTML 不需要 Node/网络。
```
重建会同时写 `qa/standalone_build.json`（大小、各部分字节、GLB 与源码 sha256）。本次构建记录见该文件。

---

## 7. 测试与验收（QA）

脚本在 `3D_Viewer/qa/`，使用 Playwright（`playwright-core`）自带 Chromium，
1440×900、DPR 1、headless、`--use-angle=metal --enable-webgl --ignore-gpu-blocklist --disable-gpu-sandbox`。

```bash
cd SDU-Campuses/3D_Viewer
python3 make_standalone.py          # 重建单文件（改了源码后）
node qa/qa_local.js                 # 本地 HTTP 版：64 项断言；写 qa/qa_local_result.json 与截图
node qa/qa_standalone.js            # file:// 单文件版：20 项断言 + 截图；写 qa/qa_standalone_result.json
python3 qa/qa_analyze.py            # 截图像素指标 + 汇总 qa/qa_report.json
```
（非 macOS 或不同 Chromium 安装位置：`SDU_CHROME=/path/to/chrome node qa/qa_local.js`。
`qa_local.js` 自带 Node 静态服务器，不依赖外部 HTTP 服务；需要先 `make_standalone.py` 才有单文件版。）

### 结果摘要（本次，详见 `qa/qa_report.json`）

- **本地 HTTP 版**：64 步 / 64 通过；`console.error` 0、`pageerror` 0、console warning 0、失败请求 0、外部请求 0（只请求本地 html/css/js/vendor/presets/两个 GLB）。
- **单文件 file:// 版**：20 步 / 20 通过；仅 1 个请求（HTML 文件本身，无网络）；console.error 0、pageerror 0。Qingdao 只解码并移除自己的 base64 数据块，Jinan 的保留到切换时才解码，之后同样从 DOM 移除。
- 截图指标（`qa_report.json → summary.images`）：30 张截图全部非黑。`qa_qingdao.png` 平均亮度 84.2/255、暗像素比例 0.0、中心区亮度标准差 22.5、量化颜色 1,307 种；`qa_jinan.png` 平均亮度 97.1、暗像素 0.0、中心区标准差 28.6、颜色 1,399 种。
- 自动旋转在本次 headless Metal 机器上测得约 45–47 fps（同时机器还在重渲视频）；工具显示 GPU 为 `ANGLE Metal Renderer: Apple M5`。青岛→济南首次切换（解码+解析 20.7 MB GLB）约 1.5–2.2 s；切回已缓存青岛约 0.8 s。首开 wall time 约 13–14 s（受系统高负载影响，环境正常时通常明显更快）。
- 覆盖：初始状态 / 懒加载 / 双校区切换（tab、数字键 1/2、缓存切回）/ 全部 18 个 preset 点击（活动芯片 + 相机位置 + FOV + target 在原射线）/ `R` 与按钮重置 / 左键拖动旋转（target 不漂）/ 滚轮缩放 / **Shift+左键平移** / 右键平移 / 自动旋转开与停（Space、aria-pressed、toast、停后静止）/ 植被隐藏与恢复（三角面、绘制调用、label、checkbox）/ 性能浮层 / 帮助对话框与 Esc / 双击聚焦 / UI 文字不溢出 / canvas 铺满 1440×900 / 截图非黑与像素指标 / 单文件 64 MB 完整加载与交互。
- 截图（均在 `3D_Viewer/qa/`）：
  - `qa_qingdao.png`、`qa_jinan.png` —— 两校全景 + 完整 UI（1440×900）
  - `qa_qingdao_library.png`、`qa_qingdao_museum.png`、`qa_jinan_zhixin.png` —— 地标机位（图书馆红瓦、博物馆、知新楼钟塔）
  - `qa_standalone_qingdao.png`、`qa_standalone_jinan.png`、`qa_standalone_library.png`、`qa_standalone_zhixin.png` —— file:// 单文件版
  - `qa_vegetation_off.png`、`qa_perf_panel.png`、`qa_help.png` —— 植被隐藏 / 性能浮层 / 帮助浮层
  - `qa/presets/<qingdao|jinan>_pXX.png` —— **全部 18 个观景台机位**（1440×900）
- 每个截图另有像素统计（平均亮度、暗像素比例、中心区亮度/饱和度方差、量化颜色数、非黑判定）在 `qa/image_metrics.json` 与 `qa_report.json → images`。
- 目检：18 张机位截图逐一检查，全部对准其 label 对应的地标（青岛：图书馆正立面与红瓦/青绿采光顶、博物馆白墙蓝幕、体育馆月形屋盖、西门石塔与「山东大学」题字及育贤轴线、会文广场日晷喷泉、华岗苑振声苑红瓦院落、凤凰居红瓦生活区、体育馆前广场；济南：知新楼钟塔、文理图书馆、大成广场轴线、文渊林法桐隧道、体育场与圆形体育馆、稷下广场叠水、邵逸夫科学馆）。见 `qa/preset_alignment.json` 的逐项 `verdict` 与备注。

### 环境与已知限制

- 开发机同时在跑 Blender 视频重渲，系统 load average 13+，所以 QA JSON 里的绝对加载耗时（`initialLoadWallMs` 等）波动较大，**不代表日常机器首开速度**；功能断言与画面不受影响。帧率同理只在 headless 下采样，结果见 `qa_local_result.json → autoRotateOn.fps`。
- 模型为真实几何但**无贴图**：近看立面是几何与 PBR 纯色；树是程序化低模团簇；部分建筑是简化白模（尤其济南周边街区是灰色体块）。这不是查看器的问题，原 GLB 如此。
- 所有材质 `doubleSided` 带来一定额外 GPU 填充率；极低端集显在 1440×900@1.75× 下可能偏低，已用自动降像素比 + 植被开关 + 可拖拽窗口缓解。
- 移动端 / 触屏布局与手势已实现（CSS ≤820px、OrbitControls touch mapping），但本次自动化验收只在桌面 1440×900 headless Chromium 进行；未在真机 Safari / Firefox 上做像素级回归。
- 双击聚焦的 raycast 对约 49 万静态三角面做朴素相交（无 BVH），单次双击在开发机约半秒内完成；不用于每一帧，不影响拖动流畅性。
- 青岛 / 济南坐标与标题取自影片海报（校区附近近似值），仅作氛围信息。
- 观景台 `fov` 来自 `presets.json` 并作为垂直 FOV；原片门为 16:9，1440×900（16:10）会略宽一点点是正常的。

---

## 8. 来源与致谢

- **几何与材质**：山东大学青岛校区、济南中心校区校园模型 GLB（本项目 Blender 5.2 源文件的 glTF 导出）。校园轮廓、建筑基底、路网等源自 OpenStreetMap 数据（ODbL）与程序化细节建模；影片海报上标注了 OSM 边界关系 548364981（青岛）与 31734968（济南），本查看器未另行下载任何在线数据。
- **机位**：`presets.json`（原 Blender 命名相机，10 + 8 景）；`CAM_xx` 原始名称在芯片 tooltip 中可见。
- **影片**：同目录《向海而书》（青岛）、《钟鸣泉城》（济南）1080p 校园影片与海报；UI 引用了“向海而书 / 钟鸣泉城”与两校坐标。
- **软件**：Three.js r170（MIT，见 `vendor/three/LICENSE`）及其 OrbitControls、GLTFLoader、BufferGeometryUtils；esbuild 仅用于构建（不随成品运行）。查看器代码、UI 主题、standalone 构建与 QA 脚本为本次任务新写。
- 本查看器为非官方校园影像衍生品；授权范围见 [许可说明](../OPEN_SOURCE_NOTES.md)。
