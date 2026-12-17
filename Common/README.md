# SDU 校园交互漫游 · SDU Campus Walkthrough

> Linux 下执行完整 Blender 测试需要中文字体。Ubuntu 可安装 `fonts-noto-cjk`，或用 `SDU_WALK_FONT` 指定有权使用的本地字体路径。普通用户只看网页版无需安装字体。

为两个山东大学校园工程（济南中心校区 / 青岛校区）准备的**统一、可直接交互游览的角色控制器**。
全部是 Blender 内置 Python（无第三方包、无网络、无渲染依赖），运行在 **Blender 5.2 LTS**
（Python 3.13）实测通过。只读场景数据、只在运行时改相机与临时对象，退出时全部还原。

```
SDU-Campuses/Common/
├── walkthrough.py                 # 核心：注册器 + operator + 纯逻辑 WalkerState/InputTracker + BVH 碰撞 + 相机 + 程序化角色 + HUD
├── inject_walkthrough.py          # 把 walkthrough.py + 中文说明注入 .blend 的 Text blocks（headless，带备份/校验）
├── launch_walk.sh                 # 可选：用 --enable-autoexec 启动；--autostart 自动进入漫游
├── launch_walk_autostart.py       # launch_walk.sh --autostart 的小助手
├── test_walkthrough.py            # 纯逻辑测试（python3）+ Blender 集成测试（headless）+ autoexec / fallback-smoke 模式
├── run_tests.sh                   # 一键跑全部测试（含注入、备份、自动运行验证、SJTU 缺省回退冒烟）
├── test_scene/
│   ├── sdu_walk_test_scene.blend            # 生成的测试场景（10 spawns，地面+3 楼+水面+0.3m 台）
│   └── sdu_walk_test_scene_injected.blend   # 已注入、可 `--enable-autoexec` 直接试
└── README.md
```

> 未改动 SJTU、Jinan、Qingdao 的模型文件；Jinan 冒烟注入只作用于 `/tmp` 下的副本。

---

## 1. 注入（每个校园 .blend 各执行一次）

```bash
BLENDER="/Applications/Blender.app/Contents/MacOS/Blender"
COMMON="SDU-Campuses/Common"

# A. 写到新文件（推荐，原文件不动）
"$BLENDER" -b --factory-startup --python "$COMMON/inject_walkthrough.py" -- \
    /path/to/input.blend /path/to/output_walk.blend

# B. 就地注入：自动先生成 <input>.walkthrough_backup_<YYYYmmdd-HHMMSS>.blend
"$BLENDER" -b --factory-startup --python "$COMMON/inject_walkthrough.py" -- /path/to/input.blend --inplace

# 选项：--backup / --no-backup（默认 inplace 备份开、显式输出不备份输入）、--script PATH、
#       --name NAME（默认 sdu_walkthrough.py）、--no-verify、--quiet
```

注入只做三件事（**几何、材质、相机、已有场景属性一概不动**，并会在保存后重新打开做校验）：

| 写入内容 | 说明 |
|---|---|
| Text `sdu_walkthrough.py` | `walkthrough.py` 的**逐字节源码**，`use_module=True`（Register），`use_fake_user=True` |
| Text `使用漫游说明.txt` | 中文说明，含**本场景实际的景点列表 / 默认出生点 / 碰撞对象 / 属性值**与排查 FAQ（非 Python，不标 use_module） |
| 所有 Scene 自定义属性 | `walkthrough_installed=True`（左下角 idle 提示开关）、`walkthrough_version`、`walkthrough_script_sha256` |

输出末尾：`INJECT_OK` 或 `INJECT_FAILED`、`INJECT_RESULT_JSON: {...}`（含 `sha256`、`verified`、
`geometry_unchanged`、`backup`、`collision_found`、`spawns` 名单）。校验内容：重开输出文件 →
两段文本存在、脚本内容与 `walkthrough.py` 一致、`use_module=True`、说明文本不是 module、
`compile()` 通过、重算网格/顶点/面/材质/集合统计与注入前**完全一致**（`geometry_unchanged=true`）。
压缩保存方式沿用输入文件（压缩输入 → 压缩输出）。

注入过程的参数：

```
--inplace | <output.blend>   二选一；output 与 input 相同也按 inplace 处理
--backup / --no-backup        缺省：inplace 备份原文件；显式输出时若目标已存在且给了 --backup 则备份旧输出
--script PATH                 要注入的脚本（默认同目录 walkthrough.py）
--name NAME                   脚本 Text 名（默认 sdu_walkthrough.py）
--no-verify                   跳过重开校验
```

**已实测**（`run_tests.sh`）：测试场景输出注入 0.3 s 内完成；Jinan 97 MB（13 spawns / COL_Collision 6038 顶点）
在 `/tmp` 副本就地注入成功，输出 6.3 MB（zstd 重压缩）、几何 digest 不变、备份生成。

---

## 2. 启动方式

打开注入后的工程，有三种等价入口：

1. **自动注册 + F8（推荐）** — Text `sdu_walkthrough.py` 已设 `use_module=True`。若 Blender 允许
   “自动运行 Python 脚本”（偏好设置 → 保存和加载 → 自动运行 Python 脚本；或打开文件时信任；或命令行加
   `--enable-autoexec`），打开工程会执行该文本主体 → `register()` 注册 `sdu.walk_start`、F8 键位、
   左下角提示 `F8 开始校园漫游 · 第三人称 / 第一人称`。**鼠标放在 3D 视图里按 F8** 即可。
   （Blender 5.2 实测：`use_module` 文本在允许自动运行时执行顶层代码，此时 `__name__ == "__main__"`，
   脚本底部的 `register()` 会被调用；不需要手动 Run。）
2. **手动 Run Script（最可靠）** — Scripting 工作区 → 文本编辑器选 `sdu_walkthrough.py` →
   ▶ Run Script（Alt+P）→ 回 3D 视图按 **F8**。
3. **F3 操作搜索** — 输入 `SDU: Start Walkthrough` / `开始或退出校园漫游`，回车（等价于 F8）。

也可用脚本启动器：

```bash
Common/launch_walk.sh path/to/campus_walk.blend              # --enable-autoexec 打开，等你按 F8
Common/launch_walk.sh path/to/campus_walk.blend --autostart  # 约 1.2 s 后自动进入漫游（可选）
```

> macOS 笔记本顶排 F8 常被映射为媒体键：按 **fn+F8**，或用 F3 搜索。
> F8 键位在 `3D View` 键位表里注册于 **addon keyconfig（仅本次会话内存，不写用户偏好）**；
> 换键：修改 `walkthrough.py` 顶部 `TOGGLE_KEY = "F8"` 后重新 Run Script / 重新注入（Esc、Q 永远能退出）。
> `launch_walk.sh` 的 `--enable-autoexec` 只影响这一次启动，不改全局偏好设置。

操作搜索里的名字是 **`SDU: Start Walkthrough / 开始或退出校园漫游`**（`bl_idname = sdu.walk_start`）。

---

## 3. 操作

| 键 | 功能 |
|---|---|
| **W / A / S / D** | 相对镜头水平朝向 前 / 左 / 后 / 右 移动（对角归一化、不超速） |
| **鼠标移动** | 环顾：进入 modal 后隐藏系统光标（Blender 5.2 的 `cursor_modal_set` 枚举没有 `'HIDE'`，用 **`'NONE'`**；代码按 `NONE → HIDE` 顺序尝试、均带捕获）；每个 MOUSEMOVE 取相对窗口中心的位移，累积到 yaw / pitch，再 `cursor_warp(中心)` 防顶边；灵敏度 **0.15°/px** |
| **方向键 ← → ↑ ↓** | 不用鼠标也能转向 / 俯仰（120°/s、90°/s） |
| **Shift（按住）** | 奔跑 **6.5 m/s**（步行 3.2 m/s） |
| **Ctrl（按住）** | 慢走 **1.6 m/s**（与 Shift 同按取慢走） |
| **Space** | 跳跃：初速 **4.2 m/s**、重力 **9.8 m/s²**、最高约 **0.90 m**；只在地面时触发（按住/空中再按无效） |
| **V** | 切换 第三人称探索员 `SDU_Explorer` ↔ 第一人称（角色隐藏；镜头 24 mm ↔ 19 mm） |
| **1 … 9** | 传送到 `walk_spawns` 第 1–9 个景点（并重置到该 spawn 的 yaw/pitch） |
| **Tab / T** | 下一个景点，循环全部（**Shift+Tab** 上一个；超过 9 个也能到） |
| **R** | 回到当前景点出生点（位置 + yaw + pitch 复位） |
| **Esc / Q / F8** | 退出漫游：停止计时器与 HUD、恢复鼠标、3D 视图区域视角、活动相机/镜头/裁剪、已有角色状态；删除本次临时角色、圆环、材质、网格、临时集合 |
| **F3 搜索** | `SDU: Start Walkthrough` |
| **操作搜索** | `sdu.walk_start`（`bl_label` 中英双语） |

退出时恢复栈（均实测）：`scene.camera` 引用、原相机的 `matrix_basis`（位置/旋转/缩放，任意
rotation_mode）与 `rotation_mode`、`data.lens / type / clip_start / clip_end`、
`region_3d.view_perspective`（以及 SpaceView3D 的 `camera` 覆盖值）、鼠标 modal 状态、已有
`SDU_Explorer` 的变换与可见性。HUD 用 blf 绘制在 3D 视图：左上标题/模式/速度/两行键位提示，
底部居中“地点 i/N · 景点名”，传送/复位/开始时的 2–3 s 大号 toast（到达 / 回到 / 欢迎来到）。

---

## 4. 场景接口（两个校区按此约定即可）

全部读取自 `bpy.context.scene`（活动场景）的自定义属性，**都可缺省**，缺省/非法时安全回退：

| 属性 | 默认 | 说明 |
|---|---|---|
| `walk_spawns` | — | JSON **字符串**：`[{"name": str, "pos": [x,y,z], "yaw": deg, "pitch": deg}, ...]`；`pos` 是双脚落点。`yaw`: 0=北(+Y), 90=东(+X), 180=南, -90=西；`pitch`: 正=抬头。也接受直接 list / `{"spawns": [...]}`。逐项校验（有限浮点/缺 name 自动补 `景点 i`），坏项跳过；全部坏/缺失则回退 |
| `walk_default` | `0` | 初始 spawn 索引；越界回退 0 |
| `walk_collision_object` | `COL_Collision` | 碰撞网格对象名 |
| `walk_collision_collection` | `90_Collision` | 在上面的对象名找不到时，从该集合取网格（优先同名，否则取顶点最多的网格） |
| `walk_eye_height` | `1.70` | 第一人称眼高（m）；非法/越界回退 1.70 |
| `campus_name` / `campus_city` | — | 中文显示名，用于 HUD 标题与生成的说明文本 |

**缺省回退**（在 SJTU 沙盘实测不崩，见 §7）：没有可用碰撞对象 → `FlatProbe`（无限 z=0 平面，
无阻挡）；没有/坏 `walk_spawns` → 单个回退出生点“当前位置”：取当前相机 XY 脚下的
`floor_at` 作为 z、沿用相机当前朝向的 yaw/pitch（限制到第三人称范围）；连相机也没有 →
“默认出生点” `(0,0,0)`，yaw 0。

### 碰撞 / 地面模型（关键算法）

* 启动时从碰撞对象的 **原始 mesh 数据** 建 `BVHTree.FromPolygons(verts, loop_triangles, all_triangles=True)`：
  用 `matrix_world @ v.co` 变换，用 `mesh.calc_loop_triangles()` 三角化。**对象 hide_viewport、
  hide_render、所在集合被隐藏甚至排除在视图层外都能读**（不依赖 depsgraph / 求值网格）。
* `floor_at(x, y)`：从 `z = max(500, bbox_top + 50)` 向下 raycast，取最高命中面 `z_hit`；无命中返回 **0.0**。
* 角色 = 半径 **0.32 m** 的圆柱：水平移动前，中心 + 圆周 8 个采样点都要满足
  `z_hit <= 当前脚高 + 0.45 m`（在地面时）或 `+ 0.10 m`（空中/跳跃时），且中心在边界内。
  因此建筑（到屋顶高的棱柱）和水面棱柱（顶 **4.0 m**）整体作为高障碍挡住整个圆柱；
  **≤0.45 m 的矮台阶可自然走上去**。跳跃时即使脚高 0.9 m 也进不了水（4.0 > 0.9+0.1）。
* 整步被挡 → 分别试只沿 X、只沿 Y，可沿墙/障碍**贴边滑动**；都走不了则该轴速度清零（无穿墙、无抖动）。
* 竖直：在地面时脚高贴 `floor_at(中心)`；脚下地面比脚低超过 `SNAP_DOWN=0.25 m` 则转为下落。
  空中每子步 `vz -= 9.8*dt; z += vz*dt`，`z <= floor` 且 `vz <= 0` 时落地贴到该最高支撑面
  （屋顶/平台可落；下方的地面/屋顶不会被穿透）。
* 边界：碰撞网格 XY 外接矩形 **内缩 0.34 m**（半径 + 2 cm）；`clamp_xy` 把中心限制在内，
  `can_occupy` 也校验边界，不能走出地面平面范围。碰撞网格很小时（<0.7 m）不设边界。
* 子步：`WalkerState.step` 把任意 dt 切成 ≤1/60 s 的子步（dt 上限 0.5 s，Runtime 再封顶
  `MAX_FRAME_DT=0.10 s`），0.4 s 的大步长也不会穿墙（实测）。
* 没有碰撞网格时 `FlatProbe` 完全等价于 z=0 无限平面（`source_name` 为空）→ 跳跃仍可落地。

> 说明：本模型把每个 XY 处的**最高面**当地面。因此它不表示“建筑物内部”、不能走桥下/屋檐下/
> 悬挑下方；这正符合“单个简化高度场”的输入约定。碰撞对象上的修改器不参与（用原始 mesh）。
> 碰撞网格的地面范围就是可活动范围（Jinan 的 `COL_Collision` 地面是 ±699.66 m；全部 13 个
> spawn 都在 ±455 m 内）。若想扩大活动范围，需要在生成模型时扩大碰撞地面平面。

### 第三人称 / 第一人称细节

* 角色 `SDU_Explorer` 是运行时在临时集合 `SDU_Walkthrough_Runtime` 里用程序化几何搭出来的低多边形探索员：
  **暖橙外套、米白围巾、青绿背包（含铺盖卷+口袋）、护目镜、宽檐探险帽、深色长裤与靴子**，
  约 **1.74 m** 高、双脚在原点（默认 eye_height=1.70 时；会按 eye_height/1.70 在 0.80–1.30 间缩放）。
  子对象：`SDU_Explorer_Head / _Backpack / _ArmL / _ArmR / _LegL / _LegR`，另有独立的
  `SDU_Explorer_Ring`（脚下暖色自发光圆环 + 前方象牙色方向箭头，始终贴在支撑面 z+0.02）。
  行走/奔跑时 AP 摆臂摆腿（正弦相位由速度积分驱动）、身体轻微起伏，跳跃时换分腿抬臂姿势；
  朝向按输入方向以 14/s 指数平滑转向，站定时保留。全部 8 个对象的 mesh/material 在退出时删除。
* 第三人称相机：`pivot = 脚 + eye_height*0.78`，相机 = pivot - view_dir(yaw,pitch)*4.5 m；
  pitch 限 **-70°…+25°**；偏移用指数弹簧平滑（14/s）。每帧对 `pivot → 相机` 做 BVH raycast：
  撞墙则把距离收到 `hit-0.25`（最小 0.18 m，不会进墙），并把相机抬高到 `floor_at(cam_xy)+0.22`
  以上（防止仰望时钻地）。相机被挤到 **<0.85 m** 时自动隐藏角色（>1.10 m 再显示，带回差）。
  相机最终始终朝 pivot（`to_track_quat('-Z','Y')`）；弹簧滞后使行走时距离约 4.3–4.7 m。
* 第一人称：相机 = 脚 + eye_height + 轻微 bob，`rotation_euler = (rad(90+pitch), 0, rad(-yaw))`，
  镜头 **19 mm**；第三人称 **24 mm**（`scene.camera.data.lens` 运行时切换并还原）。
  pitch 限 **-85°…+85°**；切换回第三人称时会把超出的 pitch 夹回 25°。
* 移动：输入方向按相机 yaw 归一化（对角不超速）；速度以指数接近目标速度（地面 14/s 加速、
  12/s 减速；空中 3.5/s 加速、0.6/s 阻尼），静止时站立、bob 权重 9/s 衰减。
* 相机初始：进入时直接 **snap** 到期望位置（镜头切换为了安全也 snap）；之后仅位置弹簧平滑
  （避免出生时从旧相机缓慢飞过去）。

---

## 5. 运行时结构 / 二次开发 API

`walkthrough.py` 把逻辑与 Blender 解耦，便于无 GUI 测试：

| 名称 | 位置 | 作用 |
|---|---|---|
| `view_dir`, `camera_euler_xyz`, `yaw_pitch_from_forward`, `third_person_pose`, `first_person_pose`, `circle_points`, `wrap_deg` | 纯函数 | 方向约定（yaw 0=+Y，90=+X）、相机欧拉/位置 |
| `InputState`, `InputTracker` | 纯 Python | 键盘状态机：重复过滤、jump 边沿、Shift/Ctrl、数字键 → `('goto', i)`、V/R/Tab/T 动作、方向键 |
| `WalkerState` | 纯 Python | 完整移动/视角/跳跃/贴墙滑动/台阶/边界/朝向/bob 状态机；`step(dt, InputState, probe)`；`look(dx,dy)`、`toggle_mode()`、`place(...)` |
| `FlatProbe` | 纯 Python | 无碰撞回退平面探针（floor 0、无阻挡、可选矩形边界） |
| `CollisionWorld` | Blender | 从场景/网格构建 BVH 高度场：`floor_at / can_occupy / clamp_xy / ray_distance`；`from_scene(scene)` 无碰撞时返回 `FlatProbe` |
| `Avatar`, `create_explorer_avatar`, `_find_existing_avatar` | Blender | 角色构建/复用/追踪；`Avatar.objects/limbs/meshes/materials/saved` |
| `WalkRuntime(scene)` | Blender | 一次漫游会话（无事件循环）：`state`, `probe`, `spawns`, `default_index`, `cam`；`update(dt, InputState)`, `look(dx,dy)`, `toggle_view()`, `teleport(i)`, `reset()`, `cycle_spawn(step)`, `cleanup()` |
| `SDU_OT_walk_start` (`sdu.walk_start`) | Blender operator | `invoke()` → modal：鼠标/键盘/定时器/绘制回调驱动 `WalkRuntime`；`_begin/_tick/_finish` |
| `register()` / `unregister()` | 模块函数 | 注册/注销 operator、F8 keymap、字体、idle hint draw handler；重复调用安全；内部用 `sys.modules['_sdu_walkthrough_registry']` 跨文本重载保存句柄（不写盘） |

**注册/清理**：`register()` 会先清掉本 operator 的旧 keymap 项与旧 idle hint 句柄，再注册类
（旧类不同则先 unregister）；`unregister()` 若有活动会话先 `_finish()`，再去掉 hint、keymap、
operator 类。`WalkRuntime.cleanup()` 幂等；临时对象/材质/集合全部删除；已有相机/角色还原。
`sys.modules` 注册表仅存在于当前 Blender 会话。

**HUD**：`bpy.types.SpaceView3D.draw_handler_add(callback, args, 'WINDOW', 'POST_PIXEL')`，
只用 `blf`（不依赖 gpu shader）。字体优先 Hiragino Sans GB（在 macOS 实测加载成功 id=25），
候选含 PingFang / STHeiti / Arial Unicode / Noto CJK / 文泉驿 / 微软雅黑 / 黑体；
环境变量 `SDU_WALK_FONT=/path/to/font.ttf` 可覆盖。加载失败时 HUD 自动切英文 ASCII（不会乱码或崩）。
HUD 绘制与文案生成全部 `try/except` 吞掉错误；每帧仅数次 `blf` 调用。

**可调参数**（`walkthrough.py` 顶部）：`TOGGLE_KEY`, `WALK_SPEED`, `RUN_SPEED`, `SLOW_SPEED`,
`JUMP_SPEED`, `GRAVITY`, `PLAYER_RADIUS`, `MAX_STEP`, `AIR_STEP`, `SNAP_DOWN`, `MOUSE_SENSITIVITY`,
`KEY_TURN_SPEED`, `THIRD_DISTANCE`, `THIRD_PITCH_MIN/MAX`, `FIRST_PITCH_MIN/MAX`,
`CAMERA_SMOOTH`, `LENS_THIRD`, `LENS_FIRST`, `THIRD_PIVOT_FRACTION`, 各种 bob 幅度等。

**模态事件一览**（`SDU_OT_walk_start.modal`）：`TIMER`（自己的 timer 句柄，约 60 Hz：`snapshot` →
`runtime.update` → HUD）· `MOUSEMOVE`（中心差 → `runtime.look` → warp 中心）· PRESS/RELEASE
（交给 `InputTracker`：对 `exit/view/reset/next/prev/goto` 做动作）· `WINDOW_DEACTIVATE/ACTIVATE`
（清空按键状态 / 重新回中）。`modal` 整体 `try/except`，异常打印一次并 `_finish`。
`_tick` 每帧确认 3D 区域仍存活且类型为 VIEW_3D、窗口场景仍是启动时场景，否则优雅退出。

---

## 6. 测试

### 一键运行

```bash
cd SDU-Campuses/Common && ./run_tests.sh
# 单独跑：
python3 test_walkthrough.py                                                 # 22 项纯逻辑测试
"$BLENDER" -b --factory-startup --python test_walkthrough.py -- --workdir /tmp/sdu_walkthrough_test
"$BLENDER" -b --factory-startup --python test_walkthrough.py -- --scene-out /tmp/my_test_scene.blend
"$BLENDER" -b --enable-autoexec injected.blend --python test_walkthrough.py -- --autoexec-check
"$BLENDER" -b injected_any.blend --python test_walkthrough.py -- --fallback-smoke
```

`run_tests.sh` 的 6 步（最近一次全部通过，退出码 0）：

1. **纯逻辑 22 项**（python3，无 bpy）：相机欧拉矩阵→方向 & 逆变换；第三人称/第一人称位姿数学；
   `InputTracker` 移动/修饰键/跳跃边沿/动作键与数字/WASD 取消/方向键；`WalkerState`：
   1 s 步行 ≈3 m、停下阻尼/朝向保持、奔跑 6.5 / 慢走 1.6、Ctrl 优先、平移 & 第三人称朝向平滑、
   对角线归一化、鼠标 & pitch 限制、V 切换朝向规则、撞墙停在 ~2.68 m、斜向沿墙滑、0.4 s 大 dt 不穿墙、
   水面（顶 4.0）阻挡含跳跃尝试、跳跃顶点 ~0.90 m & ~0.86 s 落地 & 空中不能二段跳 & 助跑跳、
   0.3 m 台阶走上/走下落回、边界 clamp、`place` 悬空下落/低于地面抬升/pitch 限制、`sanitize_spawns` 脏数据。
2. **Blender 集成 12 项**（headless 构造测试场景后同进程）：
   注册 operator + F8 + hint + 字体（重复 register 幂等）；`CollisionWorld` 在隐藏网格上读
   `floor_at`（屋顶 9/18/7、水面 4.0、平台 0.3、无命中 0）与 `can_occupy`（0.32 半径、0.45 台阶、
   空中 0.1、屋顶可站、边界 clamp、`ray_distance`）；`WalkRuntime` 初始相机位姿/lens 24、角色生成
   （8 对象、材质、**高度 1.70–1.78 m**、脚在出生点、朝向 yaw）；行走 1 s 后状态/角色/相机跟随、
   相机对准 pivot、V 切第一人称（19 mm、眼高、角色隐藏、朝向一致）、切回；传送/循环全部 10 个景点/
   无效索引拒绝/R 复位（位置+yaw+pitch+toast）；水面阻挡 + 跳跃也进不去 + 跳跃落地 + 0.3 m 台阶；
   相机撞墙拉近 & 角色隐藏/恢复、仰望时相机抬到地面以上、弹簧滞后；cleanup 删除全部临时数据并
   完整恢复相机（位置/旋转/lens 35/clip .1/500/引用）且可重复 cleanup/重启；预存 `SDU_Explorer`
   复用不删除并还原；无碰撞/无 spawns/无相机三种回退（FlatProbe、当前位置、临时 `SDU_Walk_Camera`
   的创建与删除）；**modal operator 胶水**（见下）；unregister 清掉 operator/keymap/hint 并重新注册。
   **modal 胶水测试**（`t_modal_glue`）在 background 的 window/screen/VIEW_3D area 上直接调用
   `SDU_OT_walk_start._begin / modal / _finish`（轻量替身只实现 `report`）：真实添加 timer 与
   draw handler、把 `region_3d.view_perspective` 切到 `CAMERA`、保存/替换 `SpaceView3D.camera`、
   调用 `cursor_modal_set('NONE')` / `cursor_warp` / `cursor_modal_restore`；用假事件驱动
   TIMER、'W' 按键 + 45 个 16 ms tick 行走、MOUSEMOVE(+40,+10 px) 精确转 6.0°/1.5°、V 切第一人称
   （lens 19、角色隐藏）/切回、数字键 2、Tab/Shift+Tab/T 循环、Space + tick 跳跃并落地、R 复位；
   Q 退出后检查视角、Space camera、scene.camera、相机位姿/lens、角色/注册表全部还原；再分别用
   **F8**、**Esc** 各退出一次会话，三次会话后无临时对象残留、退出后的迟到事件无害。
3. **注入输出**：`INJECT_OK`、`verified:true`、`geometry_unchanged:true`。
4. **自动运行**：`--enable-autoexec` 打开注入文件 → operator 已注册、F8 在 addon `3D View`、字体加载、两段文本存在且源码逐字节一致、scene marker。
5. **就地注入 + 备份**：第一次 `--inplace` 生成且仅生成 1 个 `*.walkthrough_backup_*.blend`；
   第二次 `--inplace --no-backup` 不再新增备份；重开确认文本/`use_module`。
6. **SJTU 缺省回退冒烟**（若 `SJTU-Minhang-Campus/SJTU_Minhang_Campus.blend` 存在）：复制到 /tmp →
   注入 → 缺省回退 `FlatProbe`、1 个“当前位置”spawn、走 30 帧、V 切换、cleanup → `FALLBACK_SMOKE_OK`。

### 真实校区冒烟（/tmp 副本，不改原文件）

* **Jinan** `Shandong_University_Jinan_Center_Campus.blend`（97 MB；对 15:23 最终副本做最终冒烟，
  此前多个迭代副本也测过且结果一致）：
  `--inplace --no-backup` 注入 OK（输出 6.5 MB、verify 通过，geometry digest `2ae5a85461ff8b2e` 不变：
  157 objects / 147 meshes / 746644 verts / 220576 polys / 66 materials；另一次带默认备份的
  `--inplace` 测试生成 97 MB 备份文件）；`--enable-autoexec` 打开 → 自动注册
  operator/F8/font 成功（AUTOEXEC CHECK PASSED）；`WalkRuntime` 初始化 **0.012 s**：
  `CollisionWorld COL_Collision (BVH)`，13 spawns（默认 `中心校区南门 · 入口`），起点 (-21.2, -455, 0)：
  1.5 s 前进到 y=-450.4；teleport 2/5/12 成功（例如 12 → `西门 · 立德大道` (-343, -158, 0)，
  相机 (-347.5,-158,1.33)）；V 第一人称相机 (…, 1.70) lens 19、角色隐藏，切回 lens 24；
  cleanup 后无 `SDU_Explorer*` 对象残留，`scene.camera` 恢复为 `CAM_01_overview_校园航拍总览`、lens 36。
  （注：`COL_Collision` 地面范围为 ±699.66 m，活动边界即此；13 个 spawn 均在范围内。
   `walk_spawns` 第 6 个 spawn 的 pitch=24 接近第三人称上限 25；该处相机因障碍/地面被碰撞夹紧是预期行为。）
* **Qingdao**：主 agent 生成 `.blend` 后按 §1 注入即可；本脚本代码无校区特化（除 `campus_name` 等属性）。

### 未在无头环境覆盖的部分（如实说明）

本环境只允许 bash/headless，**没有真实桌面 GUI 事件循环/真实鼠标键盘/GPU 呈现**。headless 中
**实际的 modal operator 胶水已被驱动验证**（真实 `wm.event_timer_add` 的 Timer 对象、真实
`SpaceView3D.draw_handler_add` 句柄、真实 `rv3d.view_perspective` 切换、真实 `SpaceView3D.camera`
保存恢复、`cursor_modal_set('NONE')`/`cursor_warp`/`cursor_modal_restore` 调用均不抛异常、退出全部
还原），见 §6 的 modal 胶水测试。仍**只能靠 GUI 人工确认**的只有：

* HUD 在真实 OpenGL/Metal 视口里的像素效果（blf 字体绘制、位置/大小是否顺眼、Hiragino 字形）；
  headless 只验证了字体可加载、字符串生成、回调挂载/移除。
* OS 级真实鼠标：光标是否被隐藏、`cursor_warp` 在用户真实指针/多显示器/远程桌面下的手感（逻辑
  测试用假 MOUSEMOVE 精确验证了像素→角度换算与回中调用）。
* 真实 GUI 事件循环里 `timer` 的约 60 Hz 节奏与按键重复（`is_repeat`）事件；逻辑用真实 Timer
  对象 + 人工 16 ms tick 驱动验证，键重复过滤由纯逻辑测试验证。
* GUI 中按 F8/F3/Esc 的键位派发本身（已确认 F8 keymap 项在 addon keyconfig 的 `3D View` 注册；
  modal 内 F8/Esc/Q 退出已验证）。macOS 顶排媒体键需 `fn+F8`。

建议主 agent 在 GUI 里做一次 30 秒人工冒烟：打开 `test_scene/sdu_walk_test_scene_injected.blend`
（或 Jinan 注入输出）→ `fn+F8` → 移动/转视角/V/1-9/Tab/R/Esc。若某平台 cursor enum 再变化，
`NONE → HIDE` 的尝试均失败时只是光标外观问题（移动逻辑不受影响）；可在 `_begin` 里加枚举值。

---

## 7. 已知限制与注意事项

* **高度场假设**：只有“每个 XY 的最高表面”，不能进建筑内部、桥下、悬挑/屋檐下方；没有天花板碰撞；
  没有动态物体/可动物体碰撞；树和路灯不参与碰撞（按输入约定）。碰撞网格的修改器不参与（用原始 mesh）。
* **碰撞网格缺失**（如 SJTU 微缩沙盘）只回退 z=0 平面：可以走、跳、切换视角，但**不是米制校园**，
  1.74 m 角色相对沙盘会显得巨大——仅保证不崩溃（`FALLBACK_SMOKE_OK` 实测）。没有 `walk_spawns` 时
  从当前相机脚下地面出发；相机很高（航拍）时也落在该 XY 地面 z 上（不会从 600 m 高空坠下）。
* **第三人称仰角上限 +25°**（再往上相机低于地面，由地面约束抬回；被挤近时会显示约 15° 的仰角）；
  需要大幅仰望时按 V 切第一人称（+85°）。pitch 上限会被夹到当前模式范围内。
* **边界 = 碰撞网格 XY 外接矩形内缩 0.34 m**。如果视觉范围大于碰撞地面（Jinan 视觉 bbox 到
  x≈1193，但 `COL_Collision` 地面只到 ±699.66），实际可走范围受碰撞网格限制；需要更大范围时
  生成阶段扩大碰撞地面平面即可。
* **请勿在漫游进行中 Ctrl+S**：相机位姿与临时角色会被存进 .blend（退出后再保存才干净）。
  若已误存：下次启动脚本会识别并**复用**已有的 `SDU_Explorer*`（仍可动画与清理时还原），
  临时相机会被当作已有相机复用并在退出时还原；但原始制作相机的位姿不会自动回来。
* **相机**：若原活动相机带约束/驱动器/动画，写 `location/rotation` 可能被它们覆盖——本控制器假设
  活动相机是普通、无约束的静态相机。共享相机数据（多个相机共用一个 Camera datablock）时，lens/
  clip/type 的临时修改也影响它们，退出时还原。相机的 `shift_x/shift_y/sensor_*` 未改。
* **不持久化**：F8 keymap 与 operator 注册只在当前 Blender 会话；每次启动都要让 Blender 自动运行
  文本（或用 --enable-autoexec / 手动 Run Script）。脚本不改用户偏好、不写注册表、不联网。
* **多窗口/切文件**：会话绑定开始时窗口里那个 3D 视图；区域关闭/类型改变或窗口切换场景时 `_tick`
  检测到并优雅结束。切到其它工作区（3D 区仍存在）时会话继续，HUD 只画在启动窗口的 3D 视图里。
  若窗口被强杀没走 `_finish`：注册表发现旧 operator 窗口已死，再次 register/启动时会先清理旧
  handler/timer 再开新会话；悬空 draw handler 检查 window pointer，不会画到别的窗口。
* **Esc 在 modal 里的拦截**：本 operator 的 modal 捕获 Esc；若个别 Blender 版本/平台先处理
  Esc，则按 Q 或 F8 同样退出。macOS 上 Ctrl 是 Control 键（不是 Command）。
* **多屏字体**：不同机器系统字体路径不同；找不到中文字体时 HUD 自动英文（功能不变）；
  可用 `SDU_WALK_FONT` 指定。字体路径仅在 macOS 实测（Hiragino Sans GB）。
* **角色高度**：默认 `walk_eye_height=1.70` 时实测约 1.74 m（帽顶）；若 `walk_eye_height` 被设为
  其它值，角色按 eye/1.70 在 0.80–1.30 倍缩放，第一人称眼高严格等于该属性。
* **输入限制**：无手柄/触屏；鼠标捕获依赖 Blender modal 的光标 warp，远程桌面/虚拟机若限制
  cursor_warp，可用方向键转向代替；CTRL/Shift 采用按键集合 + event.shift/ctrl 双保险，
  窗口失焦会清空按键状态避免“卡键”。
* **单场景**：只驱动启动时的活动 `scene`；不在后台渲染任何画面、不生成预览图/视频。
* **重复注入**：对同一文件再次注入会覆盖 `sdu_walkthrough.py` 与 `使用漫游说明.txt` 文本，
  不删除其它文本块；`--backup` 行为见 §1。注入后 F8 源码更新，需重新打开/自动运行才生效。

---

## 8. 交付清单与实测数字

| 文件 | 行数 | 说明 |
|---|---|---|
| `walkthrough.py` | 2526 | 核心（含详细中文注释；顶部可改键与参数）；最终源码 sha256 前缀 `b9419f166b94ee59` |
| `inject_walkthrough.py` | 542 | 注入 + 校验 + 备份 + 生成中文说明 |
| `test_walkthrough.py` | 1559 | 22 纯逻辑 + 12 集成（含 modal 胶水）+ autoexec / fallback 两个模式 |
| `run_tests.sh` | 93 | 6 步一键测试（最近一次 RUN_TESTS_OK） |
| `launch_walk.sh` / `launch_walk_autostart.py` | 75 / 46 | 可选启动器（`--autostart` 可选） |
| `test_scene/*.blend` | 99 KB / 167 KB | 基础 & 已注入测试场景（`--enable-autoexec` 打开可直接试） |

版本：`VERSION = "1.0.0"`；最终源码 sha256 前缀 `b9419f166b94ee59`（完整值见 `INJECT_RESULT_JSON.sha256` /
`scene["walkthrough_script_sha256"]` / `sha256sum walkthrough.py`）。`test_scene/` 内的已注入场景与
当前 `walkthrough.py` 逐字节一致。修改 `walkthrough.py` 后记得**重新注入两个校区**（或者把文本块内容替换为
最新源码并保持 `use_module=True`）。
