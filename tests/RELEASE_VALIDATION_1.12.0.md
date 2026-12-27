# 1.12.0 发布验证

测试环境为 Windows x64，界面测试使用 Edge。数据库切换使用合成工具库，未向用户的 CSP 工具库写入数据。颜色参数的原生样本和误差范围见 [1.11.1 的 CSP 5.1 对照记录](RELEASE_VALIDATION_1.11.1.md)。

## 设置与跨目录切换

- 从标题文字、图标和 `Ctrl + ,` 打开设置。检查实时主题预览、Esc 撤销、跟随系统明暗、跟随当前笔刷、错误输入、重新加载和 520 × 360 小窗口。
- 在两套相同内容、不同路径的配置间切换，核对草稿、预览缓存、工坊素材根目录、备份目标和旧版本请求拒绝。无效工具库、错误的程序文件、备份繁忙和保存失败时保留原库。
- 从发行 ZIP 解压后启动三次。手动路径缺失时保留错误提示，指定另一套中文路径后重启确认，清空路径回到自动识别并再重启。两份数据库字节均未变化。
- 在当前电脑只读确认默认工具库及 CELSYS 程序的版本资源。文件选择器取消与资源管理器定位参数使用测试替身。没有在不同真实电脑上逐一验证重定向文档、OneDrive 和自定义程序安装。

```powershell
.\.runtime\python.exe -B -X utf8 -m unittest discover -s tests -p "test*.py"
python -B -X utf8 tests/preferences_ui_smoke.py
python -B -X utf8 tests/preferences_portable_smoke.py
```

## 画板、工坊和安装包

常规单元测试运行 235 项，无失败，缺少独立快照时跳过 1 项。使用四个数据库的临时副本另跑素材目录模块，9 项通过，源文件哈希不变。16 项原有界面脚本与 3 项绘制脚本均通过。另检查普通画板、矢量重绘和工坊中的颜色变化。便携包内通过导入、杂交、试画、导出、重开、混色、喷散及防抖测试。

发布包核对 1,125 个文件。分别用 1.5.0、1.6.0、1.7.0、1.8.0、1.9.0、1.9.1、1.10.0、1.11.0、1.11.1 的便携更新器和最后三版的安装更新器验证选包与校验。隔离测试覆盖启动、浏览器回退、升级交接、安装、修复、回滚和卸载。系统注册和快捷方式由测试替身接管，未执行全局安装。安装程序未加 Authenticode 签名。

```powershell
.\.runtime\python.exe -B -X utf8 tests/release_compatibility.py
python -B -X utf8 tests/workshop_ui_smoke.py --portable
.\.runtime\python.exe -B -X utf8 tests/installer_smoke.py
.\.runtime\python.exe -B -X utf8 tests/launcher_smoke.py
.\.runtime\python.exe -B -X utf8 tests/update_handoff_smoke.py
```

## SHA-256

```text
8175009af659357689266224f714890c925c49cc476974119d4e9074d53cb86a  CSPBrushManager-1.12.0-portable.zip
615257e8c7678c79b24f34593fef86f0d4967455d83ab99ab0b12e7dfa4e122f  CSPBrushManager-1.12.0-setup-win-x64.exe
8e9fc3de0ae598b6f855e2952b40783bea0ba6f8565528f5b5b730a62531cb58  CSPBrushManager-1.12.0-SHA256SUMS.txt
d261a1b22f75d913f5f14f2694ae17d3ba55b08a3835b6cddf1567b5556c2cb7  CSPBrushManager-updates.json
```
