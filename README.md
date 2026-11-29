<p align="right"><strong>简体中文</strong></p>

<div align="center">

<!-- [占位] 顶部主视觉横幅：宽屏 1200x420，详见 assets/README.md -->
<!-- <img src="assets/hero-banner.png" alt="idle-keeper hero banner" width="100%" /> -->

# idle-keeper

<p align="center">
  <b>Idle Infinity 服务器保活：让离线挂机不被 48 小时在线规则掐断</b><br>
  文档 + 脚本模板 + 离线收益模拟器，仓库不存储任何账号凭据
</p>

<p align="center">
  <a href="https://github.com/guxiao7538/idle-keeper/releases"><img src="https://img.shields.io/github/v/release/guxiao7538/idle-keeper?style=flat&color=8250df&labelColor=161b22&logo=github&logoColor=white" alt="Release" /></a>
  <a href="#风险与免责"><img src="https://img.shields.io/badge/platform-Linux%20%2F%20WSL2-0969da?style=flat&labelColor=161b22&logo=linux&logoColor=white" alt="Platform: Linux / WSL2" /></a>
  <a href="./scripts"><img src="https://img.shields.io/badge/Scripts-bash%20%2B%20Python-8250df?style=flat&labelColor=161b22&logo=gnubash&logoColor=white" alt="Scripts: bash + Python" /></a>
  <a href="./.gitignore"><img src="https://img.shields.io/badge/%E5%87%AD%E6%8D%AE-%E4%B8%8D%E5%85%A5%E5%BA%93-10B981?style=flat&labelColor=161b22" alt="凭据不入库" /></a>
</p>

<p align="center">
  <a href="#核心优势"><b>核心优势</b></a> ·
  <a href="#工作原理"><b>工作原理</b></a> ·
  <a href="#快速开始"><b>快速开始</b></a> ·
  <a href="#文档索引"><b>文档索引</b></a> ·
  <a href="#风险与免责"><b>风险与免责</b></a>
</p>

</div>

---

## 核心优势

<!-- [占位] 动图演示：详见 assets/README.md -->
<!-- <div align="center"><img src="assets/demo.gif" alt="idle-keeper demo" width="100%" /></div> -->

| 维度 | ❌ 手动保活 | ✅ idle-keeper |
| :--- | :--- | :--- |
| **连续性** | 每天手动登录，忘一次挂机就停 | 服务器低频访问页面，48 小时活跃度不断档 |
| **凭据安全** | Cookie 散落在截图、聊天记录、仓库里 | 占位符 + 环境变量 + .gitignore，仓库零凭据 |
| **结论可复核** | 碎片笔记，收益靠感觉 | 机制引用官网原文，模拟结论一律带 95% CI |

---

## 工作原理

先搞清楚一件事：这个游戏的**地图挂机是服务端离线执行的**。点"离线挂机"之后，关浏览器、关电脑，游戏服务器都会继续刷怪、给经验、掉装备。"让挂机一直跑"本身不需要你的服务器参与。

真正需要"网页在线"的只有两件事：

1. **48 小时活跃度**：官网原文——挂机状态下超过 48 小时没有网页在线，自动挂机会被停止，重新登录后需手动再开。
2. **自动秘境**：需要 30 级 + 邮箱认证 + 挂机状态，且秘境移动有验证码。

所以服务器只做一件事：**定期让站点认为你"在线"**，别让挂机被掐断。

```mermaid
flowchart TD
    A["cron 定时任务 (低频触发)"] --> B{"选择保活方案"}
    B -->|"方案 A"| C["keepalive.sh 带本地 Cookie 请求首页"]
    B -->|"方案 B"| D["cdp_keepalive.py 通过 CDP 驱动无头 Chrome"]
    C --> E["站点记录到你在线"]
    D --> E
    E --> F["48 小时活跃度保持，服务端离线挂机继续刷怪"]
```

两条路线怎么选：

| 方案 | 适合场景 | 复杂度 | 维护成本 | 风险 |
| :--- | :--- | :--- | :--- | :--- |
| A. Cookie + curl | 只想保活，图省事 | 低 | Cookie 过期要重新导出 | 低（普通 HTTP 请求） |
| B. 无头 Chrome + CDP | 想长期稳定、以后扩展自动秘境 | 中 | 首次登录输验证码，之后基本免维护 | 自动化点击有封号风险 |

---

## 快速开始

### 方式一：AI 助手一键配置（推荐）

复制以下内容发给你的 AI 助手（Cursor、GitHub Copilot、Claude Code 等均可）：

```text
请帮我部署此项目：https://github.com/guxiao7538/idle-keeper
读取其中的 README 与 docs/保活部署.md，帮我选定方案 A 或 B，并完成服务器侧配置。
```

### 方式二：命令行

```bash
git clone https://github.com/guxiao7538/idle-keeper.git
cd idle-keeper

# 先按 docs/保活部署.md 完成前置步骤：导出 Cookie → 上传服务器 → 替换脚本里的占位符
bash scripts/keepalive.sh         # 方案 A：Cookie + curl
python scripts/cdp_keepalive.py   # 方案 B：无头 Chrome + CDP
```

### 方式三：从 Release 下载（免克隆）

> [!TIP]
> 前往 [Releases](https://github.com/guxiao7538/idle-keeper/releases) 下载打包好的脚本（zip / tar.gz），解压后按 docs/保活部署.md 配置即可。

> [!NOTE]
> 仓库内的脚本全部是模板：账号相关字段一律用占位符 `<...>` 或环境变量填写，真实 Cookie 永远不进仓库。

> [!TIP]
> 部署前先绑定邮箱：邮箱未认证时挂机约 30 级就到顶，自动秘境也需要邮箱认证。（当前账号 2026-11-26 状态：Lv1、未认证、简单模式）

---

## 文档索引

| 文档 | 内容 |
| :--- | :--- |
| [挂机方案设计](docs/挂机方案设计.md) | 加点 / 装备 / 技能三层结构，当前主线 |
| [保活部署](docs/保活部署.md) | 方案 A / B 的完整部署步骤 |
| [机制速查](docs/机制速查.md) | 游戏机制官网原文，无模拟结论 |
| [设计审查报告](docs/设计审查报告.md) | 模拟器 v1 结论作废的原因，留作教训 |
| [实验报告 v2](docs/实验报告-v2.md) | 模拟器 v2 的实验与结论 |

模拟器在 `scripts/sim/`：`engine.py` 是底座，`builds.py` / `stats.py` 建立在其上，`experiments.py` 跑实验，`data.py` 重建数据集。改模拟逻辑后先跑 `python scripts/sim/engine.py --selftest` 和 `python scripts/sim/builds.py --selftest`。

---

## 风险与免责

> [!IMPORTANT]
> 官网明确写了：请勿进行太过密集/频繁的操作或使用外挂/不合理插件，服务器可能不定时验证并对违规账号封号。本方案只做"每天访问几次页面"的低频保活，属于灰色地带但风险很低。是否使用由你自己判断。
