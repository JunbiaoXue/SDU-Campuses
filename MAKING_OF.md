# 山东大学校园 · 可步入式数字孪生沙盘 · 离线 3D 查看器 · 校园电影

> 本文记录原始制作过程。公开工程的文字已转为网格，未附带系统字体。[影片与离线版](RELEASES.md) · [授权说明](OPEN_SOURCE_NOTES.md)

**两个独立工程，两个独立 `.blend`，真实米制尺度、可操控探索员进入游览：**

| 校区 | 顶层交付文件 | 校区目录副本 | 校园核心 |
|---|---|---|---|
| **山东大学 · 青岛校区** | [Shandong_University_Qingdao_Campus.blend](Shandong_University_Qingdao_Campus.blend)（8.7 MB，内嵌漫游脚本） | [Qingdao/Shandong_University_Qingdao_Campus.blend](Qingdao/Shandong_University_Qingdao_Campus.blend) | 鳌山湾畔、即墨区滨海公路 72 号 · 西门—育贤广场—图书馆—会文广场东西主轴 · 图书馆红瓦石材、鼎形博物馆、帆影体育馆、凤凰居红瓦生活区 |
| **山东大学 · 济南中心校区** | [Shandong_University_Jinan_Center_Campus.blend](Shandong_University_Jinan_Center_Campus.blend)（6.2 MB，内嵌漫游脚本） | [Jinan/Shandong_University_Jinan_Center_Campus.blend](Jinan/Shandong_University_Jinan_Center_Campus.blend) | 历城区山大南路 27 号 · 正南门—大成广场—文理图书馆—知新楼—体育场南北主轴 · 知新楼 139.1 m 白塔、南门“怀抱”、大成广场、文渊林、刀片体育馆、稷下广场 |

> **“济南校区”口径**：山东大学在济南有中心、洪家楼、趵突泉、千佛山、兴隆山、软件园等多个校区，官方并无单一“济南校区”建制。本项目按最具代表性的 **济南 · 中心校区** 建模并在文件名中明确；不含其他济南校区。
> **顶层文件**：在原几何/材质/相机/属性原样保留的前提下，由 `Common/inject_walkthrough.py` 注入角色漫游 controller 并 zstd 重压缩（注入校验 `geometry_unchanged:true`，全量复用源工程几何）；`Qingdao/`、`Jinan/` 提供相同的公开模型与可重跑脚本。

![青岛校区十景总览](Qingdao/renders/00_contact_sheet_十景总览.jpg)

![济南中心校区八景总览](Jinan/renders/00_contact_sheet.jpg)

---

## 🧭 无需 Blender 的 3D 手动拖动查看（离线，推荐）

如果 Blender 在你的机器上出现渲染不出/显示不全，或者只想快速转着看校园，直接用独立导出的 3D 格式：

- **一步打开（双校区切换）**：下载 [SDU_Campus_3D_Viewer.html](https://github.com/JunbiaoXue/SDU-Campuses/releases/download/v1.0.0/SDU_Campus_3D_Viewer.html)（下载后打开，约 64 MB 单文件，Chrome/Safari/Edge 离线 `file://` 实测可用，**不需要 Blender、联网或安装任何东西**）；或双击 [打开3D校园查看器.command](打开3D校园查看器.command)。
- **通用 3D 文件**：[青岛校区 GLB](3D_Viewer/models/Shandong_University_Qingdao_Campus.glb)（26.9 MB）· [济南中心校区 GLB](3D_Viewer/models/Shandong_University_Jinan_Center_Campus.glb)（20.7 MB）。glTF 2.0 二进制、Y-up、1 unit = 1 m，带 PBR 材质与全部树木实例；可拖进任意 glTF 查看器/支持 GLB 的 3D 软件。
- **怎么拖**：左键拖动旋转 · 右键拖动或 Shift+左键平移 · 滚轮缩放 · 双击表面聚焦 · `R` 重置全景 · `Space` 开关自动旋转（默认关）· `1`/`2` 切换青岛/济南。左侧「观景台」青岛 10 景、济南 8 景一键飞过去；底部可关「植被」显著减轻显卡负担（青岛约 234 万→49 万三角面）。
- **数据**：真实几何+PBR 材质，无外链贴图；查看器加载后把 Geometry Nodes 树实例合并为 `InstancedMesh`（青岛 3,158 株→21 个实例桶、济南 817 株→11 个），运行在 Three.js r170 / WebGL2。全 3D 离线查看 QA 与截图见 [3D_Viewer/qa/qa_report.json](3D_Viewer/qa/qa_report.json)（本地 HTTP 64/64、file:// 单文件 20/20 步通过，零 console error、零外部请求）；操作、机位、性能限制与重建命令见 [3D_Viewer/README.md](3D_Viewer/README.md)。
- 同系列作品已独立发布至 [方寸交大](https://github.com/JunbiaoXue/SJTU-Minhang-Campus)。

---

## 🎨 B站联合封面 · 青岛 × 济南（只做封面）

![山海之间 · 青岛 × 济南 4:3 联合封面](poster/cover_preview_1200x900.jpg)

- **主交付（4:3，直接上传）**：[SDU_Qingdao_Jinan_Cover_4x3_2400x1800.jpg](SDU_Qingdao_Jinan_Cover_4x3_2400x1800.jpg) — **2400×1800，JPEG q95 4:4:4，sRGB，1.13 MB**（B站 ≤5MB 限制内，2400×1800 为 1200×900 的两倍）；无损 PNG：[同名 .png](SDU_Qingdao_Jinan_Cover_4x3_2400x1800.png)。
- **可选同设计 16:9 同步尺寸**：[SDU_Qingdao_Jinan_Cover_16x9_2400x1350.jpg](SDU_Qingdao_Jinan_Cover_16x9_2400x1350.jpg) — 从 4:3 的中央安全区 y=225..1575 精确裁切，所有标题/两校主体完整；B站双比例上传时可直接配套使用。
- 设计：左青岛图书馆红瓦/暖石/青绿采光顶 ↔ 右济南知新楼白塔；主标题 **山海之间**、中央 **青岛 × 济南**、两侧 **向海而书** / **钟鸣泉城**、朱砂印章与等深/等高线暗纹。480×360 缩略可读性已检查。详见 [poster/README.md](poster/README.md)。

---

## 🎬 校园电影正片 · 《山海之间》系列（两支独立成片 · 无 FPV）

沿用《方寸交大》正片格式，为两座校园各做一支 **45.0 秒**电影感航拍短片：2:1 宽银幕、原创配乐、真实 OSM 蓝图片头/海报片尾、逐镜中英双语字幕、调色与转场；**不是 FPV**。

| 正片 | 顶层成片 | 成片总览 / 海报 | 规格 |
|---|---|---|---|
| **青岛校区《向海而书》** / A CAMPUS BY THE SEA | `SDU_Qingdao_Campus_Film_1080p.mp4`（100.2 MiB，Releases 发布资产，见 [RELEASES.md](RELEASES.md)） | [成片总览](film/qingdao/composed_contact.jpg) · [海报](SDU_Qingdao_Campus_Film_Poster.jpg) | 45.000s · 1920×1080 · 24fps · H.264 High@L4.2 + AAC 48k stereo · −15.0 LUFS |
| **济南中心校区《钟鸣泉城》** / THE BELL OF JINAN | [SDU_Jinan_Campus_Film_1080p.mp4](https://github.com/JunbiaoXue/SDU-Campuses/releases/download/v1.0.0/SDU_Jinan_Campus_Film_1080p.mp4) · 90.5 MiB | [成片总览](film/jinan/composed_contact.jpg) · [海报](SDU_Jinan_Campus_Film_Poster.jpg) | 45.000s · 1920×1080 · 24fps · H.264 High@L4.2 + AAC 48k stereo · −15.0 LUFS |

- 青岛：从总览俯近 → 西门双塔框景图书馆 → 红瓦石材图书馆 → 鼎形博物馆 → 碧波帆影体育馆 → 会文广场 → 红瓦院落 → 凤凰居 → 升空终章
- 济南：中心校区全景 → 正南门“怀抱” → 大成广场水轴 → 文理图书馆 → 139m 知新楼 → 文渊林法桐隧道 → 体育场/刀片体育馆 → 稷下广场 → 升空终章
- 所有运镜、双语文案、分镜时间表与重跑命令见 [film/README.md](film/README.md)；最终成片校验见 [film/qa/final_qa.json](film/qa/final_qa.json)，文件哈希见 [SHA256SUMS.txt](https://github.com/JunbiaoXue/SDU-Campuses/releases/download/v1.0.0/SHA256SUMS.txt)。两支均为 **原创配乐 + 原创动态片头片尾 + 全程序化合成**，未使用外部视频/音乐素材，无 FPV 版本。
- **2026-12-17 v2 抗闪烁重制**：首版 3D 镜头只用了 12 TAA samples，EEVEE 随机阴影/Fast-GI 噪声导致部分墙面逐帧跳点；现已用 **64 samples** 重渲全部 1,740 个 3D 帧、重做合成/编码并替换顶层两份 MP4（文件名不变，新哈希见清单）。诊断与旧/新放大对照：[flicker_diagnosis.md](film/qa/flicker_diagnosis.md) / [flicker_12spp_vs_64spp.jpg](film/qa/flicker_12spp_vs_64spp.jpg)。

---

## 🚶 三步进入校园：操控探索员走进去

### 方式 A（最简单，macOS 双击启动，自动进入漫游）

- 双击 [Walk_Qingdao.command](Walk_Qingdao.command) → Blender 打开青岛校区，约 1 秒自动进入第一人称/第三人称探索。
- 双击 [Walk_Jinan_Center.command](Walk_Jinan_Center.command) → 济南中心校区。

> 它们调用 `Common/launch_walk.sh`，仅对这次启动加 `--enable-autoexec`（不改 Blender 全局设置），随后自动执行内嵌的 `sdu.walk_start`。若 macOS 首次拦截本地 `.command`，右键 → 打开，或在终端运行：
> ```bash
> cd SDU-Campuses
> ./Walk_Qingdao.command
> ./Walk_Jinan_Center.command
> ```

### 方式 B（命令行）

```bash
cd SDU-Campuses
./Common/launch_walk.sh Shandong_University_Qingdao_Campus.blend --autostart
./Common/launch_walk.sh Shandong_University_Jinan_Center_Campus.blend --autostart
# 不加 --autostart 则打开后，鼠标移到 3D 视图按 F8 / fn+F8 开始
```

### 方式 C（普通双击打开 `.blend` 后）

1. 如果 Blender 允许“自动运行 Python 脚本”，工程打开即注册 `sdu.walk_start` 与 F8 键；鼠标放在 3D 视图按 **F8**（Mac 笔记本可用 **fn+F8**）或 F3 搜索 **`SDU: Start Walkthrough / 开始或退出校园漫游`**。
2. 如果自动运行被禁用：切换到 **Scripting** 工作区 → 文本编辑器选 `sdu_walkthrough.py` → 点 ▶ Run Script（Alt+P）→ 回 **Layout**，鼠标进 3D 视图按 **F8**。
3. 每个工程内都嵌有中文 Text 块 `使用漫游说明.txt`，列出本场景全部景点、出生点、碰撞对象与 FAQ。

### 操作（第三人称探索员 / 第一人称）

| 按键 | 功能 |
|---|---|
| **W A S D** | 相对镜头水平朝向前后左右 | 
| **鼠标移动** | 环顾（modal 捕获鼠标、光标隐藏；0.15°/px） | 
| **方向键 ←→↑↓** | 无鼠标时转向/俯仰 |
| **Shift** | 奔跑 6.5 m/s（普通步行 3.2 m/s） |
| **Ctrl** | 慢走 1.6 m/s |
| **Space** | 跳跃（初速 4.2 m/s，最高约 0.9 m） |
| **V** | 切换：第三人称 **探索员 SDU_Explorer**（暖橙外套+米白围巾+青绿背包+宽檐帽，1.74 m，随行摆臂摆腿） ↔ 第一人称（眼高 1.70 m，19 mm 镜头） |
| **1–9** | 传送到 `walk_spawns` 第 1–9 个景点 |
| **Tab / T** | 下一个景点（Shift+Tab 上一个，可遍历全部 13/16 个点） |
| **R** | 回到当前景点出生点（位置+朝向+俯仰复位） |
| **Esc / Q / F8** | 退出漫游：恢复原相机、镜头、剪裁、区域视角、鼠标与游标，删除临时角色与 HUD |
| **F3** | 操作搜索 `SDU: Start Walkthrough`（同 F8） |

- 第三人称相机跟随 4.5 m 并带 BVH 防穿墙拉近；第一人称直接以眼睛高度看；角色在行走/奔跑时 bob，跑跳与转身有轻微动效。
- 景点示例：**青岛** 16 个——正门（西门）石塔前、育贤广场喷泉/校训石、图书馆西南草坪、会文广场、校友广场望博物馆、体育馆东北碧波帆影、华岗苑/振声苑院落、凤凰居 1 号楼、曦园餐厅、生命科学学院内街、东门、北门、北区景观湖；**济南** 13 个——正南门、大成广场校规石/中心水系、文理图书馆、文渊林、知新楼前广场、邵逸夫科学馆草坪、体育场、体育馆南入口、稷下广场、第一食堂生活区、北门、西门。
- **碰撞**：`90_Collision` / `COL_Collision` 是隐藏的高度场（建筑/门塔 prism 到屋顶高度、水面 prism z=4 阻挡）；角色圆柱半径 0.32 m，≤0.45 m 台阶自动上，不能进楼、不能踏入水面、不能穿过建筑；可从华岗苑/振声苑/凤凰居开放院落穿行。树木、长椅、喷泉等景观小品不参与碰撞；**不能进入建筑内部、桥下或悬挑檐下**，这是简化的高度场漫游模型。
- 提示：漫游中临时相机位置会被更新，**退出漫游后再保存 Ctrl+S**；建议直接使用启动器（不会保存任何东西）。

---

## 1. 山东大学（青岛校区）

**交付与规模**：顶层 [Shandong_University_Qingdao_Campus.blend](Shandong_University_Qingdao_Campus.blend)（8.7 MB，注入并压缩）；源工程 [Qingdao/Shandong_University_Qingdao_Campus.blend](Qingdao/Shandong_University_Qingdao_Campus.blend)。详见 [Qingdao/README.md](Qingdao/README.md)。

- **坐标与尺度**：1 BU = 1 m；+X 东 / +Y 北 / +Z 上；地面 z=0；局部切平面中心 lon 120.6820, lat 36.3656。校园南北约 2.4 km（含北门/景观湖），东西约 0.9 km。 
- **几何**：**499,912 tris / 497,578 可渲染 tris**，265,917 polys，961,716 verts；125 对象 = 113 mesh + 10 cameras + 2 lights；28 集合；91 个全程序化材质；0 外链贴图、0 未打包字体。
- **数据**：OSM 边界 way **548364981** 内 **51 栋 OSM 建筑 footprint**（含振声苑/华岗苑/凤凰居等）、140 条道路、3 处水面、41 片运动场地、7 处绿地、14 处停车、6 个门位/POI；真实底图定位，不臆造中央大湖。
- **地标精修**：
  - **图书馆**：12 层暖象牙石材立面、成对竖向窗+窗框、逐层线脚、巨型石柱门廊、**红陶瓦四坡环屋顶+中央钢构玻璃采光顶**（高约 71–74 m），西/南题字，主轴上对景。
  - **博物馆**：“鼎”字抽象——四角铜色竹简竖屏墩 + 白墙“鼎腹/鼎足” + 双耳环 + 中央抬高玻璃冠 + 深蓝幕窗，约 36 m。
  - **综合体育馆**（宋君复/碧波帆影）：约 87×162 m 月牙“月”形平面、银白帆形流线屋盖最高约 36 m、深灰肋/天窗/玻璃基座，西凹口前广场碧波池 + 三片白帆雕塑。
  - **正门（西门）+ 育贤广场**：两座 19 m 厚重石塔、金铜“山东大学”题字、石质攒尖顶、门内喷泉阵列/校训石/春花坛/旗阵/列植行道树，轴线框景图书馆。
  - **会文北/南楼 + 会文广场**：轴对称对置、日晷纹铺装、环形喷泉铜环雕塑、春花坛；**华岗苑/振声苑**：各 4 翼围合内院+红陶瓦坡顶+灰瓦脊/红瓦脊；**凤凰居/专家公寓/北区宿舍**：U 形三翼红陶瓦坡顶、U/矩形四坡顶群落 + 曦园餐厅；**科研学院楼群**：冷灰/青玻璃现代立面，不刷红瓦；东/南/北门（北门为 16.2 m 主塔+5.18 m 门房的历史转译塔门）。
- **绿化/家具**：7 种 **3,158 株** Geometry Nodes 实例树（法桐 994、国槐 1,049、银杏 585、晚樱 106、玉兰 108、连翘 78、松柏 238），春花带/喷泉/长椅/灯柱/灯球/旗杆/自行车架/校名石等；东侧海面仅为示意平面非岸线测绘。
- **自动 QA**：16/16 出生点 `ground_z=0` 且邻近可站；`COL_Collision` 2,334 tris / 5,356 verts，z 0–71.3，hide flags true；材质/字体全自包含；见 [QA/Qingdao_final_qa.json](QA/Qingdao_final_qa.json)。
- **成图**：[Qingdao/renders/](Qingdao/renders/) 10 张（8 张 1920×1080 + 2 张 1600×900，EEVEE 64 samples）+ 十景拼版。
- **准确口径**：主入口是**西侧正门（西门）**，不是南门；主轴东西向。**图书馆不是玻璃塔也不是鼎形**（鼎形是博物馆）；图书馆形制根据公开资料+施工方描述，立面细部/角塔/题字用宋体仿真，为风格化再创作；体育馆曲面膜/博物馆铜板数量/广场景观为设计推演；51 栋普通建筑高度多为估算；非测绘，详见 README 逐条澄清。

## 2. 山东大学（济南 · 中心校区）

**交付与规模**：顶层 [Shandong_University_Jinan_Center_Campus.blend](Shandong_University_Jinan_Center_Campus.blend)（6.2 MB，注入并压缩）；源工程 [Jinan/Shandong_University_Jinan_Center_Campus.blend](Jinan/Shandong_University_Jinan_Center_Campus.blend)。详见 [Jinan/README.md](Jinan/README.md)。

- **坐标与尺度**：1 BU = 1 m；+X 东/+Y 北/+Z 上；地面 z=0；校园多边形约 **0.72×0.98 km**，核心步行可逛；外围 448 栋邻域低模与地面仅作城市背景。
- **几何**：**402,449 tris / 399,805 可渲染 tris**，220,576 polys，746,644 verts；158 对象 = 147 mesh + 8 cameras + 3 lights；27 集合；66 个程序化材质；0 外链贴图、字体全打包。
- **数据**：OSM 边界 way **31734968** 内 **95 栋 OSM 建筑 footprint（57 栋有名）**，周边 448 栋 context、78 条校园相关道路（全量 305 条含周边）、4 处小水面、2 处广场、5 片运动场、45 个 POI、8 个门位。**817 株** GN 实例树（法桐 457、国槐 205、银杏 143、晚樱 12）与灌木/花境。
- **地标精修**：
  - **知新楼**：A 座 **139.1 m**——27 层白色塔身、逐层窗格/竖向线脚、退台、百叶冠层、四面钟塔（30 m 钟塔段）+ 收分尖顶；B/C 座 12/8 层翼楼向东/东南展开，多为玻璃幕墙/白色竖梃，5/6 层基座。中轴绝对 hero。
  - **正南门（2011 重建）+ 大成广场**：左右对称双 11 m 主塔 + 横梁校名 + “怀抱”柱廊 + 环形广场+校训墙；大成广场校规石、水系/喷泉、旗杆台、地雕、玉琮灯柱、花境，一条水轴直指图书馆。
  - **文理图书馆**（主轴中段 5 层，浅灰白石材+玻璃巨构门廊+馆名+屋顶天窗）。
  - **山东大学体育馆“刀片楼”**：10 层深灰合金叠板 + 40 片斜挑刀片鳍片 + 锯齿冠顶 + 条形天窗；西侧 **8 道跑道足球场/看台雨棚**，东侧球场。
  - **邵逸夫科学馆**（白楼门廊）+ 东侧小湖/喷泉；**稷下广场**（三级叠水、智泉、齐文化墙、玉璧雕塑、十圣石）；**文渊林**（法桐林/步道/石桌凳/木长廊，已按 feedback 调亮并清出林下视线）；**八马同槽铜像**；西侧 1–11 号公寓、食堂、留学生楼等生活带。
- **自动 QA**：13/13 出生点 `ground_z=0` 通过；`COL_Collision` 2,644 tris / 6,038 verts，z 0–139.1，hide flags true；见 [QA/Jinan_final_qa.json](QA/Jinan_final_qa.json)。
- **成图**：[Jinan/renders/](Jinan/renders/) 8 张+拼版（01/02/03/04/06 为 1920×1080；05/07/08 为 1600×900，EEVEE 48 samples；`05_文渊林` 已加林下暖光重渲）。
- **准确口径**：中心校区整体白/浅灰/玻璃现代风格，并非红砖校园；山大红仅作校规石/标识/文化景观强调；文渊林是主景，不做全校樱花大道。知新楼白色高层+钟塔（不是红砖钟楼）；蒋震图书馆在知新楼 D 区，OSM 无独立轮廓未单列；北门/西门为简化门廊；广场小品/钟塔分段/叠板节奏/铜像为公开文字资料上的风格化再创作；95 栋中 89 栋高度为估算（对象/数据带 `高度来源`）。

---

## 🔧 技术结构、校验与重建

**工程组织（两校统一）**：真实米制、真实 OSM footprints、手工精修地标（`04_地标精修…` 或对应集合）、程序化 PBR 材质、只读数据、10/8 个命名相机、3 盏日光/环境灯、Sky/AgX/EEVEE；成品文字已转网格。 
**漫游**：`Common/walkthrough.py`（v1.0.0，sha256 `b9419f16…6de04`）是两校共用、与场景解耦的角色控制器：纯逻辑 22 项 + Blender 集成 12 项 + modal 胶水 + 注入/自动运行 + SJTU 回退测试，`Common/run_tests.sh` exit 0。详见 [Common/README.md](Common/README.md)。 
**已通过**：两份顶层注入 .blend 重开 QA、几何 digest 与原工程一致、spawn 射线 13/13 & 16/16、碰撞对象存在、自动注册自动运行 `WALK_OPERATOR True`、原制作相机仍为默认 `CAM_01…`。**未做**：真实 GUI 像素级 HUD 截图/鼠标手感只能由你在 Blender 里体验（headless 验证覆盖 timer/事件/modal 胶水）。 

```bash
cd SDU-Campuses

# 重新生成青岛 / 济南场景（Blender 5.2，无需联网）
/Applications/Blender.app/Contents/MacOS/Blender -b --python Qingdao/source/build_qingdao.py       # ~6s
/Applications/Blender.app/Contents/MacOS/Blender -b --python Jinan/source/build_jinan.py          # 约数十秒

# 出图（使用各工程 render_qingdao.py / render_jinan.py；详见各自 README）
/Applications/Blender.app/Contents/MacOS/Blender -b Qingdao/Shandong_University_Qingdao_Campus.blend \
  --python Qingdao/source/render_qingdao.py -- --samples 64 --outdir Qingdao/renders
/Applications/Blender.app/Contents/MacOS/Blender -b Jinan/Shandong_University_Jinan_Center_Campus.blend \
  --python Jinan/source/render_jinan.py -- --outdir Jinan/renders

# 重新注入漫游（改 walkthrough.py 后；inplace 先备份）
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
  --python Common/inject_walkthrough.py -- <input.blend> <output.blend>
# 或就地：... inject_walkthrough.py -- <file.blend> --inplace [--no-backup]

# 自动 QA（只读）
/Applications/Blender.app/Contents/MacOS/Blender -b Shandong_University_Qingdao_Campus.blend \
  --python Common/qa_campus.py -- QA/Qingdao_final_qa.json

# 漫游控制器测试
./Common/run_tests.sh
```

**数据、许可、限制**
- 底图 © OpenStreetMap contributors，**ODbL 1.0**；OSM 快照 2026-12-16；本成果非官方、非测绘、高度多数为估算；地标造型为公开文字资料上的**风格化再创作**，广场/花坛/雕像/旗阵/灯具等为设计性景观，不代表实际建筑构造。详见 [Reference/](Reference/) 与各校 README 的置信度/澄清章节。
- 所有模型为静态展示+脚本运行时角色漫游；不含室内、地下室、可进入建筑内部、破坏/任务/多人；高度场碰撞不支持屋檐下/桥下/室内穿行；树木与家具不碰撞。切换第一人称/第三人称、跳跃、高速移动只在漫游 modal 中临时改变相机；退出自动还原。
