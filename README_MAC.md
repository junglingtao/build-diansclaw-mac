# DiansClaw macOS 打包工程包

## 说明
这个包是在 Windows 上生成的 macOS 构建工程包，不是最终 macOS app。
真正的 `DiansClaw.app` 必须在 macOS 上构建。

## 构建方式

### 本地构建
1. 在 Mac 上解压本包。
2. 打开终端进入目录，执行：

```bash
chmod +x build_mac.command run_dev.command
./build_mac.command
```

3. 构建完成后得到 `DiansClaw-mac.zip`。

### GitHub Actions 自动构建
推送代码到 GitHub 后，Actions 会自动构建并上传 `DiansClaw-mac.zip` 到 Artifacts。

## 最终产物结构

用户解压 `DiansClaw-mac.zip` 后得到：
```text
DiansClaw.app/          ← 双击启动
config.json             ← 可编辑的配置文件（也可通过 Web UI 修改）
providers.json          ← API Key 配置
channels.json
tools.json
.profile
workspace/              ← 智能体工作区
```

## 用户使用方式

1. 解压 `DiansClaw-mac.zip`。
2. 编辑 `providers.json`，填写自己的 `apiKey`、`apiBase`、模型。
3. 双击 `DiansClaw.app`。
4. 浏览器会自动打开 `http://127.0.0.1:8899`。

### 如果 macOS 提示"无法验证开发者"

这是正常的安全提示（因为 App 未签名）。解决方法：

**方法一（推荐）：** 右键点击 `DiansClaw.app` → 选择「打开」→ 在弹出的对话框中点「打开」。

**方法二：** 打开终端执行：
```bash
xattr -cr DiansClaw.app
```
然后双击即可。

### 配置文件说明

- **首次启动**：App 会自动将内置默认配置部署到 `~/.diansclaw/`，确保 App Translocation 场景下也能正常工作。
- **编辑配置**：可以直接编辑 zip 解压目录下的 `config.json` / `providers.json`，也可以通过 Web UI（配置面板）在线修改。
- **工作区**：默认使用解压目录下的 `workspace/`，也可在 `config.json` 中修改 `workspace` 路径。

## 安全说明
本工程包已清理：API Key、对话记录、日志、浏览器缓存、生成结果、config.env。
`providers.json` 中只保留占位符 `sk-your-api-key-here`。

## 技术说明

### App Translocation 处理
macOS 10.12+ 对从 Downloads/Desktop 等位置启动的未签名 App 会触发 **App Translocation**（透明路径随机化），导致 .app 外部的配置文件无法被找到。

**本构建已解决此问题：**
- 配置文件同时打入 `.app/Contents/Resources/`（跟随 .app 移动）
- `mac_runtime_hook.py` 优先检查 app 外部配置 → 内部 Resources → 自动部署到 `~/.diansclaw/`
- 工作区路径通过 `DIANSCLAW_WORKSPACE` 环境变量确保始终可写

### 崩溃日志
如果 App 启动失败，请查看 `~/DiansClaw-crash.log`。

## 注意
- PyInstaller 不支持 Windows 直接交叉编译 macOS app，必须在 macOS 上构建。
- 如需分发给陌生用户，建议在 Apple Developer 账号下 codesign/notarize。
- `run_dev.command` 用于开发模式运行（不打包），方便调试。
