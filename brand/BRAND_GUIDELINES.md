# 金窝（Goldnest）项目名称与 Logo 视觉规范

> 本文档为下一商用版本的品牌升级基线，涵盖项目命名、技术标识迁移策略、Logo 图形规范、色彩体系与全套交付素材说明。

---

## 1. 品牌命名规范

### 1.1 标准名称

| 项目 | 规范写法 | 说明 |
| --- | --- | --- |
| **中文正式名** | **金窝** | 用于应用中心标题、桌面图标名、网页标题、中文文档与宣传物料 |
| **英文正式名** | **Goldnest** | 首字母大写、其余小写；用于国际文档、英文页面、代码仓展示与版权声明 |
| **英文徽标体** | **GOLDNEST** | 全大写加字距，仅用于横版 Logo 副标、页脚与徽章 |
| **中英文组合** | **金窝 Goldnest** | 中英文之间保留一个半角空格；用于官网首屏、README 主标题、对外发布公告 |

**错误写法（禁止）：** `金 窝`、`金窝资产管理`、`金窝理财`、`Gold Nest`、`GoldNest`、`gold-nest`（对外展示文案中）。

### 1.2 品牌口号与一句话简介

- **中文主标语**：**金窝，把自家资产和设备都放在自己的 NAS 上。**
- **中文短标语**（应用商店副标题 / 社群传播）：**自家家当，落袋为安。**
- **英文简介**：**Self-hosted family wealth, precious metals, and device ledger on your own NAS.**

### 1.3 商用命名合规提示

1. **规避金融牌照敏感词**：产品名称与商店简介中不出现「资产管理」「资管」「理财」「财富管理」等易触及金融监管审核的词汇，改用「家庭账本」「实物估值」「设备台账」「自托管记录工具」。
2. **商标查重建议**：商用正式推广前，建议在中国商标网检索第 **9 类**（计算机软件、可下载应用）与第 **42 类**（软件设计与技术服务）。若「金窝」纯文字存在在先近似，可采用「**金窝** + **屋檐金蛋图形**」组合商标注册，显著性更强。

---

## 2. 技术标识符与下版本升级策略

> ⚠️ **重要提醒（飞牛 fnOS 数据兼容性）**：飞牛 fnOS 以 `manifest` 中的 `appname` 作为应用唯一 ID 及数据目录 `${TRIM_APP_HOME}` 的归属标识。**直接修改 `appname` 会被系统视为安装一个全新应用，而非覆盖升级旧版。**

下一版本改名时，请在以下两种方案中二选一：

| 维度 | 方案 A：平滑覆盖升级（推荐，兼容老用户） | 方案 B：全新商用版独立发行 |
| --- | --- | --- |
| `manifest` → `appname` | 保持 `j-asset-manager2` | 改为 `goldnest` |
| `manifest` → `display_name` | 改为 `金窝` | 改为 `金窝` |
| `app/ui/config` → `title` | 改为 `金窝` | 改为 `金窝` |
| `app/ui/config` → 启动项键名 | 保持 `j-asset-manager2.Application` | 改为 `goldnest.Application` |
| 前端 `<title>` 与页面主标题 | `金窝 · Goldnest`（或 `金窝`） | `金窝 · Goldnest`（或 `金窝`） |
| 浏览器缓存键前缀 | 保持 `jam_*`（避免重置用户外观偏好） | 改为 `goldnest_*`（兼容读取旧 `jam_*`） |
| FPK 文件名 | `goldnest-<ver>-<platform>.fpk` 或保持兼容 | `goldnest-<ver>-<platform>.fpk` |
| 老用户升级体验 | **直接覆盖安装，数据零迁移** | 需手动导出/导入旧数据文件 |

### 下版本改名代码排查清单

- `j-asset-manager2/manifest`：`display_name`、`desc`、`maintainer`、`distributor`
- `j-asset-manager2/app/ui/config`：`title`
- `j-asset-manager2/app/www/pages/index.html`：`<title>`、侧边栏/顶栏品牌名、Favicon `<link>` 引用
- `j-asset-manager2/ICON.PNG`、`ICON_256.PNG`、`app/ui/images/icon_256.png`、`app/ui/images/icon_64.png`
- `pack-fpk.sh`：头部注释与产物命名
- `README.md`、`README.en.md`、`CHANGELOG.md`：项目名称、图标引用与版权信息

---

## 3. Logo 图形规范（屋檐金蛋）

### 3.1 设计寓意

- **上方人字屋檐**：代表「家」与私有自托管的边界——数据留在自家屋檐下，不上云。
- **中央金蛋**：代表家庭核心财富、实物贵金属与持续累积的家底，寓意「会下金蛋的窝」。
- **下方双层窝弧**：深炭外弧与暖金内弧稳稳托住金蛋，象征可靠守护、本地持久化与写入保护。

### 3.2 画布网格与比例

- **标准基准画布**：`256 × 256`（`viewBox="0 0 256 256"`）
- **背景圆角半径**：`rx = 56`（占边长 `21.875%`，适配飞牛 fnOS 与主流桌面图标圆角视觉）
- **主体占比**：核心图形水平跨度 `210px`（约占画布宽度的 **82%**），垂直跨度 `197.5px`（约占画布高度的 **77%**），四周留白均衡紧凑（左右约 9%，上下约 11%），在 64px 桌面图标和 256px 商店展示中都具备饱满的视觉重心。
- **描边规范**：统一圆头端点（`stroke-linecap="round"`）与圆角转折（`stroke-linejoin="round"`），屋檐线宽 `18`，外窝弧线宽 `17`，内金弧线宽 `8`。

### 3.3 最小尺寸与安全净空

- **安全净空（Clear Space）**：Logo 四周至少保留不小于图标高度 **15%** 的空白区域，不与其他文字、边框或徽章紧贴。
- **最小显示尺寸**：
  - 标准应用图标（`goldnest-icon-light` / `dark`）：**不小于 `36 × 36 px`**
  - 极小尺寸（`16px – 32px` 浏览器标签页 Favicon）：**必须使用专用简化版 `goldnest-favicon.svg`**（已加粗屋檐与窝弧、省略细内弧与高光，保证像素级清晰）
  - 横版图文标志（`goldnest-lockup`）：**高度不小于 `28 px`**（对应宽度 `63 px`）

---

## 4. 品牌色彩体系

### 4.1 核心色板

| 角色 | 色名 | HEX | RGB | 使用场景 |
| --- | --- | --- | --- | --- |
| **金蛋高光** | 晨曦金 | `#FFE27A` | `255, 226, 122` | 金蛋渐变起点（0%） |
| **品牌主金** | 琥珀金 | `#F2B628` | `242, 182, 40` | 金蛋渐变中段（52%）、核心高亮 |
| **金蛋深部** | 熔金黄 | `#D48908` | `212, 137, 8` | 金蛋渐变终点（100%） |
| **窝弧点缀** | 暖棕金 | `#C98A12` | `201, 138, 18` | 浅色版内窝弧描边 |
| **深色点缀** | 亮琥珀 | `#E09B12` | `224, 155, 18` | 深色版内窝弧描边 |
| **结构主色** | 暖炭黑 | `#2E2A26` | `46, 42, 38` | 浅色版屋檐、外窝弧、中文主标题 |
| **浅色底面** | 暖米纸 | `#FFF8EC` | `255, 248, 236` | 浅色主图标底色 |
| **深色底面** | 墨炭棕 | `#231F1B` | `35, 31, 27` | 深色图标底色 |
| **深色线条** | 羊皮米 | `#F6EFE3` | `246, 239, 227` | 深色版屋檐、外窝弧、反白文字 |
| **浅色副标** | 古铜金 | `#9E7324` | `158, 115, 36` | 浅色横标 `GOLDNEST` 英文副标 |
| **深色副标** | 浅暖金 | `#E6B244` | `230, 178, 68` | 深色横标 `GOLDNEST` 英文副标 |

### 4.2 界面主题适配建议

- 应用内「**经典 / 澄明 / 纸上**」浅色模式下，导航栏优先使用 `goldnest-icon-light.svg`（或纯图形 `goldnest-mark.svg`）。
- 应用内切换至 **深色模式（Dark Mode）** 时，侧边栏/顶栏图标切换为 `goldnest-icon-dark.svg` 或 `goldnest-mark-dark.svg`，横版标志切换为 `goldnest-lockup-dark.svg`。
- 飞牛 fnOS 桌面应用图标统一使用 **浅色主版**（暖米底 `#FFF8EC` 在深色与浅色 NAS 桌面壁纸上都具备极佳对比度）。

---

## 5. Logo 变体与禁用规范

### 5.1 变体选用矩阵

| 变体文件 | 适用场景 |
| --- | --- |
| `goldnest-icon-light.svg` | **首选主图标**：fnOS 桌面、应用商店、README、浅色界面 |
| `goldnest-icon-dark.svg` | 深色主题应用内展示、深色官网/PPT |
| `goldnest-icon-fullbleed-light.svg` | iOS `apple-touch-icon`、会自动叠加圆角蒙版的商店/系统 |
| `goldnest-mark.svg` | 浅色网页顶栏、文档插图、无需圆角底框的嵌入式场景 |
| `goldnest-mark-dark.svg` | 深色网页顶栏、暗色启动页 |
| `goldnest-mark-mono.svg` | 单色印刷、PDF 水印、极简状态栏图标（支持 CSS `color` 继承） |
| `goldnest-favicon.svg` | 浏览器标签页图标（16–32px 专用优化） |
| `goldnest-lockup-light.svg` | README 顶部横幅、浅色登录/欢迎页、对外宣传页 |
| `goldnest-lockup-dark.svg` | 深色欢迎页、暗色模式 GitHub README（`<picture>` 自适应） |

### 5.2 使用禁忌（Don'ts）

1. **禁止非等比缩放**或倾斜拉扯图形。
2. **禁止随意更改色相**（例如把金蛋改成蓝色或霓虹色），单色需求请使用 `goldnest-mark-mono.svg`。
3. **禁止二次裁切圆角**：在会自动套用圆角蒙版的平台上，请使用 `goldnest-icon-fullbleed-light.svg` / `apple-touch-icon.png`，避免双层圆角露白或黑边。
4. **禁止在杂乱背景上直接放无底图形标**：若背景为复杂图片或高饱和渐变，请使用带底色的 `goldnest-icon-light` 或 `goldnest-icon-dark`。
5. **禁止拆解元素**：不要单独拿走金蛋或屋檐作为独立品牌标志。

---

## 6. 交付素材目录与替换指南

所有素材集中在 `brand/assets/` 下，完整目录如下：

```text
brand/
├── BRAND_GUIDELINES.md                        # 本规范文档
├── preview.html                               # 浏览器交互式全套预览页
└── assets/
    ├── svg/                                   # 9 份矢量源文件（最高清、开发首选）
    │   ├── goldnest-icon-light.svg
    │   ├── goldnest-icon-dark.svg
    │   ├── goldnest-icon-fullbleed-light.svg
    │   ├── goldnest-mark.svg
    │   ├── goldnest-mark-dark.svg
    │   ├── goldnest-mark-mono.svg
    │   ├── goldnest-favicon.svg
    │   ├── goldnest-lockup-light.svg
    │   └── goldnest-lockup-dark.svg
    ├── png/                                   # 标准尺寸透明 PNG（16px ~ 1024px 及 2x 横标）
    │   ├── goldnest-icon-light-1024.png
    │   ├── goldnest-icon-light-512.png
    │   ├── goldnest-icon-light-256.png
    │   ├── goldnest-icon-light-192.png
    │   ├── goldnest-icon-light-180.png
    │   ├── goldnest-icon-light-128.png
    │   ├── goldnest-icon-light-64.png
    │   ├── goldnest-icon-light-32.png
    │   ├── goldnest-icon-light-16.png
    │   ├── goldnest-icon-dark-512.png
    │   ├── goldnest-icon-dark-256.png
    │   ├── goldnest-icon-fullbleed-512.png
    │   ├── goldnest-mark-512.png
    │   ├── goldnest-mark-dark-512.png
    │   ├── goldnest-lockup-light-720x320.png
    │   └── goldnest-lockup-dark-720x320.png
    ├── web/                                   # 网页端直接可用素材
    │   ├── favicon.ico                        # 多尺寸合并 ICO（48/32/16px）
    │   ├── favicon.svg                        # 现代浏览器矢量 Favicon
    │   └── apple-touch-icon.png               # 180×180 不透明全出血方图（iOS 规范）
    └── fnos/                                  # 飞牛 fnOS 套件一键替换素材（按目标目录结构组织）
        ├── ICON.PNG                           # 64×64 PNG
        ├── ICON_256.PNG                       # 256×256 PNG
        └── app/ui/images/
            ├── icon_256.png                   # 256×256 PNG
            └── icon_64.png                    # 64×64 PNG
```

### 6.1 下版本飞牛 fnOS 图标一键替换命令

```bash
cp -R brand/assets/fnos/. j-asset-manager2/
```

### 6.2 Web 端 `<head>` Favicon 接入片段

将 `brand/assets/web/` 下的 3 个文件放入 Web 静态根目录（如 `j-asset-manager2/app/www/`）后，在 `index.html` 的 `<head>` 中加入：

```html
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#FFF8EC" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#231F1B" media="(prefers-color-scheme: dark)">
```

### 6.3 GitHub README 深浅色自适应横标片段

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/assets/svg/goldnest-lockup-dark.svg">
  <img src="brand/assets/svg/goldnest-lockup-light.svg" width="220" alt="金窝 Goldnest">
</picture>
```
