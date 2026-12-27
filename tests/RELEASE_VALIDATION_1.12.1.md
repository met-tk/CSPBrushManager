# 1.12.1 窗口边框与浅色主题验证

## 原生窗口

在 Windows x64 隔离桌面使用正式启动器和独立配置，主题设为暖纸。用 `PrintWindow` 将该测试窗口的客户区绘制到内存，分别在四条边的中点向内 2 个物理像素取色。首次打开及最大化后还原时，8 个采样点均为 `#F8F7F3`。在相同坐标核对 `WM_NCHITTEST`，左、右、上、下边缘均可调整大小。安装版另测启动、重复启动和正常关闭。

网页侧测试检查主题对应的窗口消息、取消预览、保存后重新加载、系统亮暗切换及 520 × 360 小窗口。外部浏览器回退窗口的系统边框由浏览器管理。主窗口外框取色测试只覆盖内嵌 WebView2。

## 浅色主题

在 Edge 中读取实际生效的文字色与背景色。每款主题检查正文、次要文字、强调色与面板、底色、选中背景组成的 9 对颜色，记录最低对比度。此检查不包括禁用控件和图片内容。

| 主题 | 面板 | 最低文字对比度 |
| --- | --- | --- |
| 暖纸 | `#F8F7F3` | 4.91∶1 |
| 雾蓝 | `#F1F5F7` | 4.61∶1 |
| 青瓷 | `#F1F5F0` | 4.73∶1 |
| 藕粉 | `#F8F3F2` | 4.84∶1 |

## 构建与回归

常规单元测试运行 235 项，无失败，缺少独立快照时跳过 1 项。用四份临时数据库副本补跑素材目录模块，9 项通过，源文件哈希未变。16 个界面回归脚本和 3 个绘制脚本通过。

使用项目便携运行时构建 1.12.1 安装版和便携版，核对 1,125 个文件。验证从 1.5.0 至 1.12.0 的 10 个便携版和从 1.10.0 至 1.12.0 的 4 个安装版更新器能够选中并校验相应的包。便携包以合成工具库启动三次，检查手动路径修复、主题持久化和恢复自动识别。安装程序未加 Authenticode 签名。

```powershell
.\.runtime\python.exe -B -X utf8 tests/launcher_smoke.py --case release
.\.runtime\python.exe -B -X utf8 tests/launcher_smoke.py --case installed
python -B -X utf8 tests/preferences_ui_smoke.py
python -B -X utf8 tests/preferences_portable_smoke.py
python -B -X utf8 tests/workshop_color_smoke.py
.\.runtime\python.exe -B -X utf8 tests/release_compatibility.py
```

## SHA-256

```text
4d92b9e7dfb2d06d1e760889e31fc47f6049cd00a4561de1e2c093440bce22a5  CSPBrushManager-1.12.1-portable.zip
d1f35da412ba1c5ef9b2225fa3d5dbeb40b235f7f1372151738a48afbbaab061  CSPBrushManager-1.12.1-setup-win-x64.exe
6941e50d121e28e70fb492a2cfbe103ec5cfa6d9731b6d848cd3c067ac4643e5  CSPBrushManager-1.12.1-SHA256SUMS.txt
6e758f733a9f2d20bf584f691c38ac59fd826797dc2143f71b8d47aa3d2d87b3  CSPBrushManager-updates.json
```
