<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/assets/svg/goldnest-lockup-dark.svg">
  <img src="brand/assets/svg/goldnest-lockup-light.svg" width="220" alt="金窝 Goldnest">
</picture>

# 金窝 Goldnest

金窝，把自家账本、贵金属实物估值与设备台账，稳稳放在自己的 NAS 上。

**简体中文** · [English](README.en.md)

[下载 4.1.1 ARM](https://github.com/maasjack/J-money2/releases/download/v4.1.1-arm/goldnest-4.1.1-arm.fpk) · [安装方式](#安装方式) · [功能介绍](#功能介绍) · [品牌规范](brand/BRAND_GUIDELINES.md) · [更新日志](CHANGELOG.md) · [问题反馈](https://github.com/maasjack/J-money2/issues)

**fnOS / 飞牛 NAS · 同源桌面小窗口 · 本地文件存储 · MIT**

</div>

![总览报表：总资产、K 线走势与账户构成](docs/images/reports.png)

## 项目简介

**金窝（Goldnest）**是一款面向个人与家庭的自托管家庭账本、贵金属实物估值与设备台账工具，支持以飞牛 fnOS 原生套件或纯 Python 3 源码方式运行：

- **家庭账本**：手动维护多成员、多账户余额与定期盘点，自动生成 K 线 / 折线走势、构成环形图与透视表。
- **贵金属实物估值**：按件登记 Au999 黄金、Au750 黄金与 Pt950 铂金，打开应用自动获取人民币现货参考行情，并同步计入家庭总计与历史走势。
- **家庭设备管家**：登记数码、外设、家电及网络设备，自动计算使用时长与日均持有成本，支持事件记录与备注。
- **完全自托管**：所有数据以明文 CSV / JSON 存储在自己的 NAS 或本地目录中，不依赖云端数据库，不提供银行账户自动抓取。

> 应用界面为中文，顶部的语言切换仅切换文档语言。

## 下载

| 文件 | 适用环境 | 下载 |
| --- | --- | --- |
| **4.1.1 ARM 安装包** | ARM64 架构飞牛 fnOS（手动安装 FPK） | [下载 `.fpk`](https://github.com/maasjack/J-money2/releases/download/v4.1.1-arm/goldnest-4.1.1-arm.fpk) · [SHA-256](https://github.com/maasjack/J-money2/releases/download/v4.1.1-arm/goldnest-4.1.1-arm.fpk.sha256) · [发布页](https://github.com/maasjack/J-money2/releases/tag/v4.1.1-arm) |
| **最新源码** | Python 3 环境，本地运行或自行打包 | [下载 ZIP](https://github.com/maasjack/J-money2/archive/refs/heads/main.zip) |

当前版本仅提供 ARM64 FPK，请勿安装到 x86 设备。下载后可通过以下命令核对 SHA-256：

```text
402c63e06fc3cad6459fc8d9984590d46d249d8814ea89f5644f95a1f1c6c07e  goldnest-4.1.1-arm.fpk
```

## 安装方式

### 飞牛 NAS：手动安装

1. 下载 `goldnest-4.1.1-arm.fpk`，无需解压。
2. 登录飞牛 fnOS，进入 **应用中心 → 手动安装**，选择该 FPK 并完成安装。
3. 启动「金窝」，点击应用图标即可在 fnOS 桌面同源窗口内打开（兼容 HTTPS 桌面）。
4. 也可在局域网浏览器直接访问 `http://<NAS 内网 IP>:9080/pages/index.html`。
5. 首次使用时，在「设置 → 家庭成员」添加成员，随后在「账户」「贵金属」「设备管家」中录入数据。

### 电脑或服务器：从源码运行

需要 Git、Python 3 和现代浏览器。后端仅使用 Python 标准库，无需安装第三方依赖；前端通过 CDN 加载 Tailwind CSS、Lucide 和 Chart.js。

```bash
git clone https://github.com/maasjack/J-money2.git
cd J-money2
python3 goldnest/app/server/server.py --port 9080 --data-dir ./local-data
```

启动后访问 `http://localhost:9080/pages/index.html`，按 `Ctrl+C` 停止服务。

> **网络安全说明**：后端无内置登录鉴权且监听所有网卡，请仅在可信内网使用；如需远程访问，请通过飞牛桌面入口、VPN 或带认证的反向代理，切勿直接将 9080 端口暴露到公网。

## 功能介绍

| 模块 | 核心能力 |
| --- | --- |
| **总览报表** | 总计概览、账户与贵金属构成环形图、K 线（日/月/季/年）与折线面积走势图、隐私脱敏模式 |
| **账户管理** | 多账户、多持有人、多分类管理，页内弹窗快速新增与调账，完整保留余额历史 |
| **定期盘点** | 按持有人分组查漏补缺，支持批量录入盘点余额 |
| **透视表** | 按账户、家庭成员、分类多维筛选与汇总 |
| **贵金属** | 按件登记 Au999 / Au750 / Pt950，自动获取人民币参考行情，支持每件 1–2 张实物照片、出售/转出、回收站恢复、成员联动改名与含照片的 JSON 备份，按购买日计入历史走势 |
| **设备管家** | 支持按类型/位置分类卡片展示，居中弹窗维护详情、1–2 张设备照片（含备份恢复）、笔记、事件，自动计算使用天数与日均成本 |
| **安全门禁** | 4 位 PIN 解锁保护，新设备或新网络自动要求验证，连续输错自动临时锁定，支持修改 PIN 与让其他设备重新验证 |
| **设置与外观** | 集中管理家庭成员、安全设置与数据导入导出；内置「经典」「澄明」「纸上」三套风格及浅色/深色模式，外观偏好持久化到 NAS 跨设备同步 |
| **写入保护** | 读取失败禁止保存；写回校验服务端版本号防旧页覆盖；页面刷新或关闭不会无条件写回 |

## 界面截图

以下截图使用虚构演示数据，不包含真实家庭财务信息。

### 账户与页内弹窗

![账户余额、持有人及账户类型](docs/images/accounts.png)

![新增账户：在一个页内表单中填写所有信息](docs/images/account-dialog.png)

![设备详情：在当前列表上方打开，可以编辑、添加笔记和事件](docs/images/device-dialog.png)

### 设备台账与设置中心

![同一类型的设备卡片横向排列，每个类型独占分类区块](docs/images/devices-type.png)

![风格选择、家庭成员与数据管理入口](docs/images/settings.png)

### 多套视觉风格

![澄明：冷白底色、青绿重点和清晰的数据层级](docs/images/style-clarity.png)

![纸上：暖色纸感、衬线标题和横向导航](docs/images/style-paper.png)

## 数据与备份

| 数据项 | 飞牛安装版路径 | 源码运行默认路径 |
| --- | --- | --- |
| 完整家庭账本 | `${TRIM_APP_HOME}/data.csv` | `local-data/data.csv` |
| 完整设备库 | `${TRIM_APP_HOME}/devices/devices.json` | `local-data/devices/devices.json` |
| 设备实物照片 | `${TRIM_APP_HOME}/devices/photos/` | `local-data/devices/photos/` |
| 贵金属明细、行情与快照 | `${TRIM_APP_HOME}/metals/metals.json` | `local-data/metals/metals.json` |
| 贵金属实物照片 | `${TRIM_APP_HOME}/metals/photos/` | `local-data/metals/photos/` |
| 页面风格与明暗偏好 | `${TRIM_APP_HOME}/appearance.json` | `local-data/appearance.json` |
| PIN 与已信任设备（无需备份，删除即重置 PIN） | `${TRIM_APP_HOME}/security.json` | `local-data/security.json` |

- 浏览器缓存仅作辅助展示，服务端数据文件才是完整备份依据。
- 页面导出的 CSV 不包含部分成员配置与沉默账户设置；完整迁移或备份请直接复制上述服务端文件（复制/恢复前先关闭页面并停止应用）。
- 建议重要盘点后与版本升级前在 NAS 之外保留一份备份副本，详见 [账本位置、备份与恢复指南](docs/data-backup.md)。请勿向公开仓库或 Issue 上传真实账本。

## 开发与测试

应用运行源码位于 `goldnest/`，打包脚本位于 `scripts/`，品牌规范与素材位于 `brand/`，产品与规划文档位于 `docs/`。

```bash
# 打包 ARM 安装包（输出至 dist/，需 Bash、Python 3、tar 与 md5/md5sum）
bash scripts/pack-fpk.sh 4.1.1 arm

# 运行持久化与网关回归测试（需 Node.js 22+ 与 Python 3，仅使用临时目录）
python3 tests/auth.py
node tests/ledger-persistence.mjs
python3 tests/metals-persistence.py
python3 tests/devices-persistence.py
python3 tests/cgi-entry.py
```

## 更新记录

当前最新版本为 **4.1.1**，新增 4 位 PIN 门禁（新设备或新网络自动要求验证）以及贵金属与设备台账的实物照片（每件/每台 1–2 张，含备份恢复）。完整逐版本记录请查看 [CHANGELOG.md](CHANGELOG.md)。

## 开源协议

本项目原创代码采用 [MIT License](LICENSE)（Copyright © 2026 maasjack）。前端引用的 [Tailwind CSS](https://github.com/tailwindlabs/tailwindcss)、[Lucide](https://github.com/lucide-icons/lucide)、[Chart.js](https://github.com/chartjs/Chart.js) 等第三方项目分别遵循其原有开源协议。
