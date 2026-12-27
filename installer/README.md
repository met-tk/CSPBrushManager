# Windows 发布与更新

安装版和便携版使用同一组应用文件。构建时先验证应用白名单和运行环境指纹，再生成便携 ZIP、逐文件 SHA-256 清单和卸载程序。安装程序将三者一起嵌入，安装时无需联网。程序与运行环境之外的个人文件不进入发布包。

## 架构来源

| 项目 | 在本仓库采用的做法 |
| --- | --- |
| [Jot 1.8.0 的发布脚本](https://github.com/met-tk/Jot/blob/v1.8.0/scripts/prepare-release.ps1) 与 [应用内更新器](https://github.com/met-tk/Jot/blob/v1.8.0/Services/AppUpdateService.cs) | Windows 单文件安装程序、安装版和便携版分别选包、明确确认后安装 |
| [OnKyou 1.0.24 的更新器](https://github.com/met-tk/OnKyou/blob/v1.0.24/desktop/updater.cjs) 与 [安装配置](https://github.com/met-tk/OnKyou/blob/v1.0.24/installer/onkyou.iss) | 每用户安装、安装标记、正式版本列表和备用清单、独立镜像投票、失败后回滚 |
| [Tampo 1.7.0 的更新助手](https://github.com/met-tk/Tampo/blob/v1.7.0/Installer/SilentUpdater.cs) | 检查目标版本、父进程和就绪信号，退出后更新并重启 |

这里以现有 Python 服务和 .NET Framework 启动器实现以上流程，未引入 Electron 或第三方安装框架。注册项参考 [Windows 卸载信息](https://learn.microsoft.com/en-us/windows/win32/msi/uninstall-registry-key)，发布信息遵循 [GitHub Releases API](https://docs.github.com/en/rest/releases/releases)。

## 构建

在 Windows x64 的项目根目录使用已有的 PowerShell 和 .NET Framework。优先调用本机已有的 Roslyn 编译器，缺少 SDK 时使用系统随附的 C# 编译器。便携运行环境的准备方法见 [项目说明](../README.md)。无需全局安装任何构建工具。

```powershell
.\build-launcher.ps1
.\.runtime\python.exe -B -X utf8 tools\package_portable.py --check
.\.runtime\python.exe -B -X utf8 tools\package_portable.py --release --notes RELEASE_NOTES.md
.\.runtime\python.exe -B -X utf8 tests\release_compatibility.py
```

先同步修改 `VERSION` 及 `RELEASE_NOTES.md`。所有校验通过后，`dist` 中应有以下四个待发布文件。安装程序的 `--verify` 仅校验内置文件，不安装程序。构建脚本不会推送代码、创建远程标签或发布文件。

| 文件 | 用途 |
| --- | --- |
| `CSPBrushManager-<版本>-setup-win-x64.exe` | 安装、同版本修复、升级 |
| `CSPBrushManager-<版本>-portable.zip` | 全量便携包，兼容 1.5 起的旧版客户端 |
| `CSPBrushManager-<版本>-SHA256SUMS.txt` | 前两个文件各自的 SHA-256 |
| `CSPBrushManager-updates.json` | 兼容旧客户端的单份正式发布对象，包含更新说明、文件名、长度、完整下载地址和摘要 |

`--archive` 仍可单独构建便携版。若本版本已有安装程序，应改用 `--release`，避免发布清单丢失安装包。制作正式版本时将四个文件一同上传到 `met-tk/CSPBrushManager` 同一个 `v主版本.次版本.修订号` 的 Release，确认文件完整后再发布。已经公开的版本请使用新版本号更新，避免覆盖既有摘要。

## 工作方式

- **位置**　安装目录为 `%LOCALAPPDATA%\Programs\CSPBrushManager`。安装标记、卸载程序和程序文件在此处。数据目录为 `%LOCALAPPDATA%\CSPBrushManager`，含 `data`、浏览器配置和 `.updates`。便携版都在解压目录。程序不主动合并两套用户数据。
- **系统集成**　运行安装程序并确认后，会创建当前用户开始菜单快捷方式，可选桌面快捷方式，以及 `HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\io.github.met-tk.CSPBrushManager`。不会设置全局 PATH、服务或开机启动。卸载从临时副本运行，仅删除本应用管理的文件及对应的快捷方式、卸载记录。Windows 临时目录中可能留下小型卸载副本。
- **发现更新**　默认启动约 2.5 秒后及每 6 小时检查，也可手动检查。优先读取 GitHub 最近 30 条发布记录，按数字版本选择最高的非草稿正式版。遇到限流或连接错误时读取 `releases/latest/download/CSPBrushManager-updates.json`。官方元数据异常时会停止。官方文件缺少 digest 时，仅使用同版 SHA256SUMS 中精确匹配且唯一的文件记录。
- **可选镜像**　默认关闭。启用后，若两个官方入口均不可用，每批最多向四个内置节点查询，须有两个不同根域对版本、包名、大小和摘要达成一致。只有内置节点已返回有效候选且未达共识，才会经 jsDelivr 读取 [MirrorHub 节点清单](https://github.com/mihsian77/MirrorHub)。动态节点只可佐证内置结果，不能提供可执行文件下载地址。下载仅尝试 GitHub 和最多六个内置镜像。校验失败不会更换来源继续安装。镜像交叉核对和 SHA-256 都不能替代发布者数字签名。
- **交接**　安装版把下载的安装程序暂存在用户数据目录内，匹配大小、SHA-256、PE 标识和文件版本，在禁止写入及删除共享的文件句柄仍打开时启动。安装程序检查自身路径、父进程映像、目标版本和互斥体，先验包再回应 `ready`。收到 `apply` 后才等待管理器退出，在互斥体保护下替换文件，保留桌面快捷方式偏好。便携版使用经过校验的暂存 Python 环境完成替换。两种方式均不保留可以跨会话直接执行的更新指令。
- **恢复**　操作异常时，安装程序按相反顺序恢复已移动的文件和系统集成。回滚未完成时保留程序目录旁的 `.csp-*` 暂存区。强行断电或终止安装进程会中断内存中的回滚流程。请保留原目录和暂存区，用同版或更高版本修复。安装标记缺失且目录非空时请先备份并移开原程序目录。请勿删除单独的用户数据目录。

## 验证

```powershell
.\.runtime\python.exe -B -X utf8 -m unittest discover -s tests -v
.\.runtime\python.exe -B -X utf8 tests\installer_smoke.py
.\.runtime\python.exe -B -X utf8 tests\update_handoff_smoke.py
.\.runtime\python.exe -B -X utf8 tests\launcher_smoke.py
python -B -X utf8 tests\update_ui_smoke.py
```

安装演练将安装根目录、快捷方式和临时文件放在项目的 `.qa` 下，使用测试专用的文件记录代替系统卸载注册项，并记录重启版本。Windows 进程、互斥体、管道、文件锁、快捷方式和安装事务均实际执行。正式程序没有测试路径参数或模拟注册表入口。兼容性测试读取本地 1.5.0 至 1.9.1 的 Git 标签，需要完整标签历史。
