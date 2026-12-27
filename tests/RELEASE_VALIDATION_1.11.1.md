# 1.11.1 颜色变化与画板验证

在 Windows x64 上测试。原生样本在断网的 CLIP STUDIO PAINT EX 5.1.0 独立桌面中导入和试画。工具库扫描只读，导出到内存或临时目录。浏览器端使用 Edge。样本、截图和个人素材不随仓库或发行包分发。

## 原生颜色样本

使用硬度、浓度和不透明度均为 100% 的圆笔，关闭笔径笔压、间隔浓度调整与防抖。主色 A 为 `#B43C5A`，副色 B 为 `#14A0DC`。固定输入时关闭对应动态，在笔迹不透明中心取样。表中 RGB 顺序为红、绿、蓝。

| 条件 | CSP 实测 | 自动回归 |
| --- | --- | --- |
| 色相 +120° 和 −240° | 90, 180, 60 | 固定色相、颜色范围和重新载入 |
| 饱和度 +50%、−50% | 180, 0, 45 和 180, 150, 158 | 绝对增减后限制到有效范围 |
| 明度 +35%、−35% | 255, 85, 128 和 91, 30, 45 | 绝对增减和通道舍入 |
| 色相 +120°，标准混合 50%，主副色都变化 | 155, 100, 110 | 先调整选中的颜色，再混入副色 |
| 同样条件，仅主色、仅副色 | 55, 170, 140 和 200, 40, 125 | 原生对照组以 B 为主色、A 为副色。表格按 A 为主色交换两个单色目标 |
| 固定 RGB 素材与双色灰度素材 | 彩色样本保留原色。灰度样本的黑部用主色、白部用副色 | 用三段色带检查原色、蒙版和中灰插值，覆盖仅副色变化和 100% 副色 |
| 每笔随机、每笔尖随机 | 每笔只抽取一次笔画颜色，逐笔尖输入在笔画内生效 | 检查同笔稳定、跨笔差异、负下限、动态关闭保值和三笔预览，不要求两端使用相同随机数 |

逐笔尖色相能写入 −360° 至 360°。每笔色相是 0° 至 180° 的随机幅度。色相、饱和度和明度的随机下限最小为 −100%，与副色混合的随机下限最小为 0%。用 5 档下限和多次落笔验证范围与方向，未推断 CSP 的随机数生成器。

**感知混色**　A 和 B 等量混合、无色相变化时，五档 CSP 实测值依次为 `114/103/142`、`128/106/143`、`139/108/144`、`146/110/145`、`151/113/146`。画板用 LMS 三通道的加权几何平均近似副色混合，亮度校正使用五档幂值。此组逐通道误差不超过 6，不能据此保证其他颜色的误差上限。画布上已有颜料的混色仍用原有的快速模型。

## 其他原生对照

- **喷散**　用窄椭圆粒子核对独立角度、固定喷枪方向和径向分布。原生粒子方向标记 256 跟随喷枪，512 朝向中心，128 可叠加随机。角度回归通过二阶矩检查实际印记。
- **模糊**　在两块相邻纯色上试画。自动模式下，88 px 和 128 px 圆笔的过渡半径约为 13 px 和 19 px。固定模式用 0、1、2、5、10、16、30 px 试画。浏览器回归抽取边界两侧 8 个位置，覆盖纯模糊、50% 颜料及自动模式忽略残留固定值。比较红通道，容差 2。
- **水彩边缘与修正**　按手册区分实时和抬笔后处理。用合成事件核对抬笔前后像素、慢速增强阈值、快速减弱、锐角保留和减压后的短尾。手写笔部分未做真实数位板的逐点对照。
- **矢量**　检查颜色变化、带笔压的直线、控制点移动、整体移动和撤销时的颜色稳定性。保留可编辑中心线。形状变化造成印记数量变化时，局部随机位置仍可能移动。

资料来自 CSP 官方的[颜色变化](https://help.clip-studio.com/zh-tw/manual_tc/810_subtools/18.htm)、[笔尖素材](https://tips.clip-studio.com/en-us/articles/679)、[墨水](https://help.clip-studio.com/en-us/manual_en/810_subtools/I.htm)、[修正](https://help.clip-studio.com/en-us/manual_en/810_subtools/C.htm)、[喷散与起收笔](https://help.clip-studio.com/en-us/manual_en/810_subtools/S.htm)和[水彩边缘](https://help.clip-studio.com/en-us/manual_en/810_subtools/W.htm)。近似计算参考 [LMS 变换](https://ixora.io/projects/colorblindness/color-blindness-simulation-research.html)和[减色混合中的加权几何平均](https://scottburns.us/subtractive-color-mixture-1/)。未添加运行时依赖。

## 自动检查的覆盖范围

- 常规单元回归运行 231 项，无失败。因常规目录没有隔离快照，单独补测素材目录。在临时目录提供四个数据库副本后，该模块的 9 项检查通过，原库哈希未变。
- 工坊对画板的参数检查覆盖 129 个常规设置、22 个动态通道各 4 种输入、21 项起收笔控制及 4 路角度。检查了 2,153 支工具的参数一致性与导出回读，覆盖 6,424 条素材记录。比较的内容包括当前值、初始值和素材。此项不代表在 CSP 中逐支导入试画。
- 本机画板扫描覆盖 54 类共 2,449 个子工具。2,170 个画笔或橡皮预设通过试画与逐像素撤销，213 个图形预设通过手势与撤销，另核对 66 个依赖底图、选区或对象的流程。分项口径不同，不相加。
- 16 套既有浏览器回归和 4 套 Node 检查覆盖图层、选区、填充、复制贴图、渐层、液化、文字、矢量、动画、备份、更新与墨水合成。工坊另测无工具库、实际工具库和解压后的发行包。

```powershell
.\.runtime\python.exe -B -X utf8 -m unittest discover -s tests
.\.runtime\python.exe -B -X utf8 tests\workshop_parity_audit.py --local
.\.runtime\python.exe -B -X utf8 tests\workshop_library_check.py
python -B -X utf8 tests\workshop_color_smoke.py
python -B -X utf8 tests\pad_color_smoke.py
python -B -X utf8 tests\vector_color_smoke.py
python -B -X utf8 tests\brush_native_smoke.py
python -B -X utf8 tests\correction_smoke.py
python -B -X utf8 tests\pad_library_smoke.py --strokes --drawings --workflows
python -B -X utf8 tests\workshop_ui_smoke.py --portable
.\.runtime\python.exe -B -X utf8 tests\release_compatibility.py
```

### 超大喷散笔刷

两支 2,000 px 喷散预设的粒子密度为 1，粒子尺寸分别为 1,104 px 和 800 px。在 701 × 378 的画板上各做 32 轮试画，每轮先用笔输入，未出墨时补一次鼠标输入。两支分别有 5 轮和 19 轮未留下可见像素。它们的喷散范围远大于画板。没有为通过测试而缩小实际喷散范围或提高密度。平时可放大画板或临时调小笔径。

全库回归对大于画板短边的喷散笔刷使用固定随机序列，最多尝试 16 组笔和鼠标输入。仍要求有可见变化并能逐像素撤销。该设置仅在浏览器测试派发输入事件时生效。

## 构建与升级

两次独立构建的四个文件 SHA-256 相同，每次核对 1,124 个打包文件。用 1.5.0、1.6.0、1.7.0、1.8.0、1.9.0、1.9.1、1.10.0、1.11.0 的便携更新器及后两版的安装版更新器离线核对选包和校验。安装、修复、失败回滚、保留用户数据、卸载及升级重启在隔离测试目录验证，系统注册、快捷方式等由测试替身接管。启动器覆盖便携、安装、回退和超时场景。未在本机全局安装，未发布到 GitHub。安装程序未加 Authenticode 签名。

```text
1a5d5b491ca63ccdde4a7249ed8d202b5d65765e45bc7fc0876f6550215bc96e  CSPBrushManager-1.11.1-portable.zip
f3476dd23b9e1fcf4d0b342528f5064c7391bbf8c932041203493c5199ec26f5  CSPBrushManager-1.11.1-setup-win-x64.exe
ffeda8f86e737310aabe117ede77aa37fa16be0dc003a12a03ff37e64a8af6dd  CSPBrushManager-1.11.1-SHA256SUMS.txt
3095c8db966b813bb69404ab73d8ac6ba53f56d6c7504a6fde37a847c75f4856  CSPBrushManager-updates.json
```

## 模拟范围

画板从素材预览图推断表现色，低饱和度彩色素材和纯黑白图像可能误判。复杂水彩叠色、笔压与倾角采样、防抖曲线、喷散分布和矢量重采样仍可能与 CSP 有差异。ABR 无法保存全部 CSP 动态。调好后建议用 `.sut` 或 `.sutg` 在目标 CSP 环境复核。
