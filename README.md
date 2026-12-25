<p align="center">
  <img src="docs/assets/banner.jpg" alt="Lyngvi Banner" width="100%" />
</p>

<h1 align="center">Lyngvi</h1>

<p align="center">
  基于 Docker 与 <code>sing-box</code> 透明代理构建的隔离式 Linux 桌面工作区<br/>
  面向 4K HiDPI 深度美化 · 原生亮色菜单 · 双层状态栏 · 单源零重启个性化
</p>

---

## 项目简介

**Lyngvi** 是一个开箱即用的容器化 Linux 桌面环境（XFCE + Selkies WebRTC），基于开源项目 [GoldCage](https://github.com/jidouqie) 进行界面美化、交互修复与多实例隔离增强。

它在保持底层安全隔离与透明代理能力不变的前提下，重点优化了 4K HiDPI 显示体验、任务栏与状态栏交互、纯隧道流量统计以及单源个性化配置——适合需要长期在多套独立网络/账号环境中进行开发与日常办公的用户。

> **命名与许可说明**：项目遵循上游 **PolyForm Noncommercial License 1.0.0**（仅限非商业用途），详见 [LICENSE](LICENSE)。上游版权声明：`Copyright 2026 jidouqie (https://github.com/jidouqie)`。

---

## 核心特性

- **透明代理与安全收敛**
  - `sing-box` 独立网络容器接管桌面容器全部出站流量（TUN 模式），内置 kill-switch 与 `resolv.conf` 锁定，杜绝 DNS/IP 泄漏。
  - 桌面容器默认收敛能力（`cap_drop: [NET_RAW, MKNOD]`），启用 `SELKIES_ALLOWED_ORIGINS` 与 `SELKIES_COMMAND_ENABLED=false`。
- **4K HiDPI 自适应任务栏与原生菜单**
  - 自研 `smarttasklist` 任务栏插件（C / `libxfce4windowing`，多阶段镜像内自动编译）：支持滚轮切窗、分组与完整原生暗色右键菜单，修复延迟销毁导致的按钮失效问题。
  - HiDPI 物理像素 strut 准确避让，底部任务与窗口最大化无遮挡。
- **双层状态栏与纯隧道流量统计**
  - 集成第二行状态栏（`panel-statusbar`）：徽章标签、实时上下行速率、Today/Month/Total 流量统计、CPU、RAM、时钟与出口 IP 一键刷新（带旋转动画与成功反馈）。
  - 流量仅统计 `tun0` 接口（无 `tun0` 时回退 `eth0`），剔除 Selkies 桌面视频流与重复计数。
  - 三档宽度自适应（`>=910` 完整 / `780..909` 紧凑 / `<780` 精简），小屏不重叠；顶部 `i` 提示卡与小眼睛显隐开关可随时控制。
- **单源热个性化（零重启）**
  - 只需在宿主机 `avatar/` 目录放入 `avatar.png`、`background.jpg`、`title.txt`，即可实时同步头像、壁纸、网页标题与图标。
  - 目录留空时自动回退为 Lyngvi 默认主题（克莱因蓝芬里尔 4K 壁纸与默认头像）；支持通过 `UI_TITLE=Desktop` 隔离内部环境变量，不向容器进程泄露自定义名称。

---

## 环境推荐

| 项目 | 推荐配置 | 说明 |
| --- | --- | --- |
| **宿主机系统** | Windows 11 + WSL2 或 macOS / Linux | 均需安装 Docker Desktop（或 Docker Engine） |
| **硬件建议** | 4 核+ CPU / 16GB~32GB RAM / SSD | 单实例建议预留 `4GB~6GB` 内存；多开请按实例数叠加 |
| **WSL2 配置** | `memory=16GB~22GB`、`swap=8GB` | 在 `%USERPROFILE%\.wslconfig` 中建议开启 `autoMemoryReclaim=gradual` |
| **代理软件** | 支持 SOCKS5 + HTTP 混合端口 | 如 Clash Verge / Mihomo / v2rayN 等，需提供可连通的上游代理 |
| **客户端浏览器** | Chrome / Edge（推荐 `--app` 模式） | 独立无地址栏窗口体验最佳，快捷键与剪贴板最稳定 |
| **显示缩放** | 4K / Retina：`BOX_SCALE=2` | 1080p 普通屏请改为 `BOX_SCALE=1` |

`%USERPROFILE%\.wslconfig` 示例（修改后需执行 `wsl --shutdown` 生效）：

```ini
[wsl2]
memory=22GB
swap=8GB
autoMemoryReclaim=gradual
```

---

## 快速安装与多开建议

### 1. 获取源码并准备配置

```bash
git clone https://github.com/jwzhukevin/Lyngvi.git
cd Lyngvi

cp .env.example .env
cp proxy/sing-box.json.example proxy/sing-box.json
```

按需编辑以下文件：
- **`.env`**：设置 `COMPOSE_PROJECT_NAME`、`BOX_HOSTNAME`（如 `lyngvi-dev`，直接 `docker compose up` 时必填）、`DESKTOP_PORT`、`SSH_PORT`、`BOX_TZ`、`BOX_LANG`、`BOX_SCALE`、`MEM_LIMIT` 与构建期 `PROXY_URL`。
- **`proxy/sing-box.json`**：填入你的真实上游代理地址与端口（该文件已被 `.gitignore` 忽略，不会被提交到 Git）。

### 2. 启动容器

```bash
docker compose up -d --build
```

启动后访问 `http://localhost:3000`（或你在 `.env` 中配置的 `DESKTOP_PORT`）。

> 也可以在浏览器中使用独立应用窗口打开：
> ```bash
> chrome.exe --app=http://localhost:3000
> ```

### 3. 应用 Lyngvi 桌面美化（可选）

使用内置工具为指定实例的 `data/` 目录应用完整主题、双层状态栏、亮色图标与提示卡：

```bash
python3 tools/lyngvi-ui/apply_styling.py \
  --data-dir ./data \
  --label "Lyngvi" \
  --accent "#7aa2f7"
```

支持的常用参数：
- `--data-dir`（必填）：实例挂载为 `/config` 的宿主机 `data/` 目录路径。
- `--label`：第二行状态栏左侧徽章文字（默认 `Lyngvi`）。
- `--accent`：徽章与活动工作区高亮色（Hex，如 `#7aa2f7`、`#9ece6a`）。
- `--gtk-theme` / `--xfwm4-theme` / `--icon-theme` / `--cursor-theme`：自定义系统主题。

### 4. 多实例隔离建议

如果需要同时运行多个相互独立的桌面实例，建议：
1. **独立目录**：为每个实例复制独立的项目目录（各自拥有独立的 `.env`、`proxy/sing-box.json`、`avatar/` 与数据卷）。
2. **独立标识与端口**：确保每个实例的 `COMPOSE_PROJECT_NAME`、`PROJECTS_VOLUME`、`CACHE_VOLUME`、`DESKTOP_PORT`、`SSH_PORT` 互不冲突。
3. **独立上游代理**：在各自的 `proxy/sing-box.json` 中指向不同的上游节点或端口，实现网络与指纹完全隔离。

---

## 日常使用建议

- **目录规划**
  - `/workspace/projects`：容器原生 Docker 命名卷，适合存放代码仓库、虚拟环境、`node_modules` 等高频小文件（I/O 性能远高于跨系统挂载盘）。
  - `/workspace/{code,Desktop,Downloads}`：与宿主机共享的文件交换目录，适合临时传文件、截图与下载。
- **顶部栏与状态栏操作**
  - **`i` 按钮**：展开快捷提示卡，查看当前实例的常用路径与操作说明。
  - **小眼睛按钮**：一键显示 / 隐藏第二行状态栏（也可运行 `toggle-statusbar` 切换）。
  - **IP 刷新按钮**：点击出口 IP 右侧刷新图标可即时重测当前隧道出口与归属地。
  - **任务栏**：在窗口按钮上滚轮可快速切换窗口，右键可打开完整暗色原生菜单（新建实例、最小化、置顶、移动工作区、关闭等）。
- **环境自检**
  - 在容器终端内运行 `box-check`，可快速核对代理连通性、DNS、时区、语言与核心服务状态。

---

## 个性化建议

Lyngvi 默认使用项目根目录下的 `./avatar/` 文件夹作为**单源个性化入口**（挂载为容器内 `/usr/local/share/avatar:ro`；多实例部署时可在 `.env` 中通过 `AVATAR_DIR=../avatar` 指向外部目录）：

| 文件 | 作用 | 留空时行为 |
| --- | --- | --- |
| `avatar/avatar.png` | 顶栏头像、桌面/浏览器图标来源 | 自动回退为 Lyngvi 默认头像 |
| `avatar/background.jpg` | 桌面壁纸（建议 4K 无损 JPEG） | 自动回退为 Lyngvi 默认 4K 芬里尔壁纸 |
| `avatar/title.txt` | 浏览器窗口/标签页标题（纯文本一行） | 默认显示 `Lyngvi` |

- **零重启热更新**：修改或替换 `avatar/` 内的文件后，桌面与网页标题会自动检测并刷新，无需重建容器。
- **多开区分技巧**：配合 `tools/lyngvi-ui/apply_styling.py --label "..." --accent "#..."`，可以为不同实例设置不同的状态栏徽章文字与主题强调色，一眼区分当前窗口。
- **隐私安全建议**：`avatar/` 内容已被 `.gitignore` 忽略（仅保留 `.gitkeep`），个人头像、壁纸与标题不会被误提交到 Git 仓库。

---

## 目录结构

```text
Lyngvi/
├── compose.yaml              # 核心 Docker Compose 编排（含安全收敛）
├── compose.dmi.yaml          # 可选 DMI 身份配置覆盖
├── .env.example              # 环境变量配置模板
├── desktop/                  # 桌面镜像构建与初始化脚本（含 smarttasklist 源码）
├── proxy/                    # sing-box 透明代理配置模板与 resolv.conf
├── tools/lyngvi-ui/          # 通用 UI 美化脚本、提示卡与状态栏开关
├── tests/                    # 核心逻辑单元测试（Python/C）与变异测试套件
├── docs/                     # 架构说明、输入处理文档与品牌视觉资源
├── windows/                  # Windows 宿主机辅助脚本
├── mac/                      # macOS 宿主机辅助脚本
└── LICENSE                   # PolyForm Noncommercial License 1.0.0
```

更多底层架构细节请参阅 [docs/architecture.md](docs/architecture.md) 与 [docs/input-drop.md](docs/input-drop.md)。

---

## 测试与代码健康

仓库内置无第三方依赖的核心单元测试（Python + C）与自动化变异测试脚本：

```bash
# 运行 Python 核心逻辑单元测试
python3 -m unittest discover -s tests -v

# 运行 Python + C 自动化变异测试（门槛 >= 85%）
python3 tests/mutation_test.py
```

---

## 致谢

- 感谢上游项目 [GoldCage](https://github.com/jidouqie) 提供的容器化桌面架构、透明代理隔离与跨平台辅助脚本基础。
