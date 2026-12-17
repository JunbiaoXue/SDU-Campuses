# 山海之间 · 山东大学青岛与济南中心校区

**Shandong University · Qingdao & Jinan Central**

[**在线体验 · Explore in 3D**](https://junbiaoxue.github.io/SDU-Campuses/)　·　[离线版 · Offline HTML (64 MB)](https://github.com/JunbiaoXue/SDU-Campuses/releases/download/v1.0.0/SDU_Campus_3D_Viewer.html)　·　[影片与下载 · Releases](https://github.com/JunbiaoXue/SDU-Campuses/releases/tag/v1.0.0)　·　[English](#english)

[![山海之间 · 山东大学青岛与济南中心校区](SDU_Qingdao_Jinan_Cover_16x9_2400x1350.jpg)](https://junbiaoxue.github.io/SDU-Campuses/)

在青岛，从西门沿育贤广场走向红瓦图书馆。按下 **2**，镜头就来到济南，沿大成广场一路望向知新楼。两个校区共 **18 个观景台**，也可以在 Blender 中切换到第一人称漫游。

支持 WebGL 2 的桌面浏览器即可打开。左键拖动旋转，右键平移，滚轮缩放，双击聚焦。按 **R** 回到全景，**空格** 开关自动旋转。按 **1 / 2** 切换青岛和济南。 如果画面卡顿，可关闭植被。

| 青岛 · 图书馆 / Qingdao Library | 济南 · 知新楼 / Zhixin Tower |
|:---:|:---:|
| ![青岛 · 图书馆 / Qingdao Library](3D_Viewer/qa/qa_qingdao_library.png) | ![济南 · 知新楼 / Zhixin Tower](3D_Viewer/qa/qa_jinan_zhixin.png) |

## 影片 · Films

| 1080p MP4 | 时长 / Duration | 制作 / Making of |
|---|---:|---|
| [向海而书 · A Campus by the Sea](https://github.com/JunbiaoXue/SDU-Campuses/releases/download/v1.0.0/SDU_Qingdao_Campus_Film_1080p.mp4) | 45 s | [分镜与配乐](film/README.md) |
| [钟鸣泉城 · The Bell of Jinan](https://github.com/JunbiaoXue/SDU-Campuses/releases/download/v1.0.0/SDU_Jinan_Campus_Film_1080p.mp4) | 45 s | [制作说明](film/README.md) |

## 模型与源码 · Models and source

| 校区 / Campus | 编辑 / Edit | Web / glTF | 机位 / Views |
|---|---|---|---:|
| [青岛 · Qingdao](Qingdao/) | [Blender](Shandong_University_Qingdao_Campus.blend) | [GLB](3D_Viewer/models/Shandong_University_Qingdao_Campus.glb) | 10 |
| [济南中心 · Jinan Central](Jinan/) | [Blender](Shandong_University_Jinan_Center_Campus.blend) | [GLB](3D_Viewer/models/Shandong_University_Jinan_Center_Campus.glb) | 8 |

**进入校园漫游**　用 Blender 5.2 打开根目录的工程。若要使用第一或第三人称模式，先核对内嵌的 [漫游脚本](Common/walkthrough.py)，仅为可信工程启用脚本，鼠标移入 3D 视口后按 `F8`。详见[操作说明](Common/README.md)。

[项目制作笔记](MAKING_OF.md) · [查看器实现与机位](3D_Viewer/README.md) · [版本与文件校验](RELEASES.md) · [许可与数据来源](OPEN_SOURCE_NOTES.md)

## English

Visit the red-roofed library in Qingdao, then press **2** to see Zhixin Tower in Jinan. Press **1** to return to Qingdao. Explore 18 viewpoints in the browser or use the optional first-person walkthrough in Blender 5.2. The Jinan model covers the Central Campus only.

[Open the web viewer](https://junbiaoxue.github.io/SDU-Campuses/) or download the [self-contained HTML](https://github.com/JunbiaoXue/SDU-Campuses/releases/download/v1.0.0/SDU_Campus_3D_Viewer.html) and open it locally. Use a WebGL 2 browser. Drag to orbit, right-drag to pan, scroll to zoom and double-click to focus. **R** resets the view. **Space** toggles rotation. Hide trees for better performance.

The repository includes the scenes, GLBs, Python scripts and film production files. The offline viewer and both finished films are [release downloads](https://github.com/JunbiaoXue/SDU-Campuses/releases/tag/v1.0.0). The published Blender files use mesh lettering. Rebuilding the original typography requires locally installed fonts.

## 本地开发 · Local development

从仓库根目录启动，浏览器访问 [localhost:8765](http://127.0.0.1:8765/)。Run from the repository root. The web viewer needs no npm packages.

```sh
git clone https://github.com/JunbiaoXue/SDU-Campuses.git
cd SDU-Campuses
python3 -m http.server 8765 --bind 127.0.0.1 --directory 3D_Viewer
```

可选，重新生成单文件离线版。Optional offline build from the repository root.

```sh
npm install --no-save esbuild@0.28.2
python3 3D_Viewer/make_standalone.py
```

## 许可 · Licensing

独立创作，山东大学非官方项目。建筑外观和高度含艺术化处理，不可用于导航或测绘。

Unofficial artistic reconstruction. Original code [MIT](LICENSE) · Original models, films, music, images and documentation [CC BY 4.0](LICENSES/CC-BY-4.0.txt) by [JunbiaoXue](https://github.com/JunbiaoXue/SDU-Campuses) · Map data [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](LICENSES/ODbL-1.0-NOTICE.txt) · [Three.js MIT](3D_Viewer/vendor/three/LICENSE).

**同系列 · Also explore**　[方寸交大 · SJTU Minhang](https://github.com/JunbiaoXue/SJTU-Minhang-Campus)
