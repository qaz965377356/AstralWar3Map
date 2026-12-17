# 工具使用边界

安装与检查完全独立，均不会启动 Godot。仅 play 脚本会在明确手动运行后先执行 Godot 资源导入，再打开游戏。公司 Mac 默认禁止执行 play 及任何 Godot 命令。

项目固定 Godot 4.8 stable .NET 和 .NET SDK 10.0.405。便携安装位置可用 ASTRAL_TOOLS 覆盖。安装脚本从官方站点获取文件，SDK 校验 SHA512，Godot 校验 SHA256。Mac 可用 ASTRAL_INTERFACE=en0 指定下载网卡，也可通过 ASTRAL_CACHE 提供已下载的 sdk.tgz 和 engine.zip。首次编译使用编辑器包里的 GodotSharp 本地源，不依赖额外的 NuGet 源。

- Apple Silicon 默认位置为 ~/.local/share/astral3d。运行 bash Tools/check.sh 可执行纯逻辑测试、四份角色资产检查并编译 Game。
- Windows x64 默认位置为 %LOCALAPPDATA%\Astral3D。setup-windows.cmd 安装后，check.cmd 做离线检查，play.cmd 才启动游戏。PowerShell 的环境变量仅在该进程内生效。
- 需要在 IDE 中单独编译时，在当前 shell 加载环境。macOS 使用 source Tools/env.sh，Windows PowerShell 使用 . ./Tools/environment.ps1。项目根的 NuGet.Config 读取 ASTRAL_FEED。
- 重建美术源需要 Blender 3.4.1，环境变量 BLENDER 指向可执行文件。脚本直接使用已归档贴图，不使用在线生成或其他外部服务。只复制游戏和资产运行时无须安装 Blender。


## 月下演武场

- `play.cmd` 在 Windows 上用 `--recovery-mode` 做无窗口资源导入，避免普通导入时编辑器崩溃。进入游戏时按正常模式加载 C# 和素材。日志分别位于 Dist/import.log 和游戏用户目录。
- `play.cmd -Verify` 是用户明确启动的窗口测试。它通过 Godot 输入事件走完选人、战斗、重置和胜利回选，截图和 verify.log 在 Dist 下。测试结束时退出。check.cmd 和安装脚本都不会调用它。
- `powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File Tools/package-demo.ps1 -Destination D:\AstralDemo` 会把游玩、编译、离线验算所需文件复制到一个新目录。目标须未占用。另附的两份岑霁早期文件供原有回归测试使用。打包不包含引擎、构建缓存、Blender 工程或评审资料。按 [DEMO.md](../DEMO.md) 启动。
- [战斗资源烘焙与验收](../ArtSource/Court/README.md)独立于旧原型的 rebuild-art 流程。
