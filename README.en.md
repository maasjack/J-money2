<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/assets/svg/goldnest-lockup-dark.svg">
  <img src="brand/assets/svg/goldnest-lockup-light.svg" width="220" alt="金窝 Goldnest">
</picture>

# 金窝 Goldnest

Self-hosted family ledger, precious metals valuation, and device inventory on your own NAS.

[简体中文](README.md) · **English**

[Download 4.1.1 ARM](https://github.com/maasjack/J-money2/releases/download/v4.1.1-arm/goldnest-4.1.1-arm.fpk) · [Installation](#installation) · [Features](#features) · [Brand Guidelines](brand/BRAND_GUIDELINES.md) · [Changelog](CHANGELOG.md) · [Issues](https://github.com/maasjack/J-money2/issues)

**fnOS NAS · Same-Origin Desktop Window · Local File Storage · MIT**

</div>

![Overview report with total balance, candlestick chart, and account composition](docs/images/reports.png)

## About

**金窝 (Goldnest)** is a self-hosted tool for individuals and families to track household ledgers, physical precious metals, and personal devices on a fnOS NAS or any Python 3 host:

- **Household Ledger**: Track balances across multiple accounts and household members, run periodic balance checks, and inspect candlestick/line trends, composition charts, and pivot tables.
- **Precious Metals Valuation**: Log individual `Au999` gold, `Au750` gold, and `Pt950` platinum items with automatic CNY spot reference quotes on open, integrated into total holdings and historical trends.
- **Device Inventory**: Track electronics, peripherals, and home hardware with purchase dates, usage duration, average daily ownership cost, notes, and lifecycle events.
- **Fully Self-Hosted**: All data is stored locally in transparent CSV and JSON files on your own NAS—no cloud database and no automatic bank account scraping.

> **Language note:** The application UI is currently in Chinese; the language switcher above applies to documentation only.

## Download

| Artifact | Target Environment | Download |
| --- | --- | --- |
| **4.1.1 ARM Installer** | ARM64 fnOS (manual FPK install) | [Download `.fpk`](https://github.com/maasjack/J-money2/releases/download/v4.1.1-arm/goldnest-4.1.1-arm.fpk) · [SHA-256](https://github.com/maasjack/J-money2/releases/download/v4.1.1-arm/goldnest-4.1.1-arm.fpk.sha256) · [Release page](https://github.com/maasjack/J-money2/releases/tag/v4.1.1-arm) |
| **Latest Source** | Python 3, local run or custom packaging | [Download ZIP](https://github.com/maasjack/J-money2/archive/refs/heads/main.zip) |

Only ARM64 FPK packages are provided for this release—do not install on x86 devices. SHA-256 checksum:

```text
402c63e06fc3cad6459fc8d9984590d46d249d8814ea89f5644f95a1f1c6c07e  goldnest-4.1.1-arm.fpk
```

## Installation

### fnOS NAS: Manual Installation

1. Download `goldnest-4.1.1-arm.fpk` above without extracting it.
2. Sign in to fnOS, open **App Center → Manual Installation**, and select the FPK file.
3. Start **金窝** and launch it from App Center or the fnOS desktop—it opens directly inside a same-origin desktop window (HTTPS compatible).
4. Alternatively, open `http://<NAS LAN IP>:9080/pages/index.html` directly from your LAN browser.
5. Add household members under **设置 → 家庭成员**, then add accounts, precious metals, or devices.

### Computer or Server: Run from Source

Requires Git, Python 3, and a modern browser. The backend uses only the Python standard library (no `pip` packages needed); the frontend loads Tailwind CSS, Lucide, and Chart.js from CDNs.

```bash
git clone https://github.com/maasjack/J-money2.git
cd J-money2
python3 goldnest/app/server/server.py --port 9080 --data-dir ./local-data
```

Open `http://localhost:9080/pages/index.html` in your browser. Press `Ctrl+C` to stop the server.

> **Network security:** The backend has no built-in login authentication and binds to all interfaces. Deploy only on a trusted private network. For remote access, use the fnOS desktop gateway, a VPN, or an authenticated reverse proxy—never expose port `9080` directly to the public internet.

## Features

| Area | Highlights |
| --- | --- |
| **Overview Reports** | Total holdings, account & precious metals composition doughnut chart, candlestick (day/month/quarter/year) and line/area trend charts, privacy hide-balance toggle |
| **Accounts** | Multi-account, multi-holder, categorized tracking with in-page dialogs and full balance history |
| **Balance Reviews** | Periodic batch balance entry grouped by account holder to catch missing updates |
| **Pivot Tables** | Multi-dimensional summaries and filters by account, member, and category |
| **Precious Metals** | Per-item `Au999` / `Au750` / `Pt950` tracking, 1–2 item photos stored on NAS, automatic CNY spot quotes (`gold-api.com`), sold/transferred states, recycle-bin restore, atomic member rename sync, JSON backup/import (with photos), purchase-date historical valuation |
| **Device Inventory** | Grouped card shelves (by type or location), centered detail/edit dialogs, 1–2 device photos stored on NAS (with backup/restore), notes & events, service age and daily cost calculations |
| **PIN Lock** | 4-digit PIN gate requiring verification on each new device or network, brute-force lockout, PIN change and device revocation in Settings |
| **Settings & Themes** | Centralized member, security & data management; **Classic**, **Clarity**, and **Paper** themes in light/dark mode synced across devices via NAS storage |
| **Write Protection** | Failed loads block saving; server revision checks prevent stale overwrites; page close/refresh never writes unconditionally |

## Screenshots

All screenshots use fictional demo data and contain no real financial information.

### Accounts & In-Page Dialogs

![Account balances, holders, and categories](docs/images/accounts.png)

![Add an account with all fields in one in-page form](docs/images/account-dialog.png)

![Device details open over the inventory with editing, notes and events](docs/images/device-dialog.png)

### Device Inventory & Settings Hub

![Cards arranged side by side within separate device type sections](docs/images/devices-type.png)

![Appearance selection, household members, and data management](docs/images/settings.png)

### Visual Themes

![Clarity: cool white surfaces and teal accents](docs/images/style-clarity.png)

![Paper: warm tones, serif headings, and horizontal navigation](docs/images/style-paper.png)

## Data and Backups

| Data | fnOS Installation | Source Run Default |
| --- | --- | --- |
| Complete household ledger | `${TRIM_APP_HOME}/data.csv` | `local-data/data.csv` |
| Complete device inventory | `${TRIM_APP_HOME}/devices/devices.json` | `local-data/devices/devices.json` |
| Device photos | `${TRIM_APP_HOME}/devices/photos/` | `local-data/devices/photos/` |
| Precious metals, quotes & snapshots | `${TRIM_APP_HOME}/metals/metals.json` | `local-data/metals/metals.json` |
| Precious metal photos | `${TRIM_APP_HOME}/metals/photos/` | `local-data/metals/photos/` |
| Theme & light/dark preference | `${TRIM_APP_HOME}/appearance.json` | `local-data/appearance.json` |
| PIN & trusted devices (no backup needed; delete to reset PIN) | `${TRIM_APP_HOME}/security.json` | `local-data/security.json` |

- Browser storage is only a viewing cache; always back up the server-side files above.
- UI CSV exports omit some member metadata and excluded-account settings. For complete backups or restores, close open pages, stop the service, and copy/replace the server files directly.
- See the Chinese [backup and recovery guide](docs/data-backup.md) for detailed instructions. Never commit or upload real financial data to repositories or issues.

## Development and Testing

Active application source lives in `goldnest/`, packaging scripts in `scripts/`, brand guidelines and assets in `brand/`, and guides/PRDs in `docs/`.

```bash
# Build ARM FPK package (outputs to dist/; requires Bash, Python 3, tar, md5/md5sum)
bash scripts/pack-fpk.sh 4.1.1 arm

# Run persistence & gateway regression tests (Node.js 22+ & Python 3, temp dir only)
python3 tests/auth.py
node tests/ledger-persistence.mjs
python3 tests/metals-persistence.py
python3 tests/devices-persistence.py
python3 tests/cgi-entry.py
```

## Changelog

The latest release is **4.1.1**, adding a 4-digit PIN lock for new devices and networks plus 1–2 item photos for both precious metals and device inventory (with backup/restore). See [CHANGELOG.md](CHANGELOG.md) for the full version history.

## License

Original code is licensed under the [MIT License](LICENSE) (Copyright © 2026 maasjack). Third-party libraries including [Tailwind CSS](https://github.com/tailwindlabs/tailwindcss), [Lucide](https://github.com/lucide-icons/lucide), and [Chart.js](https://github.com/chartjs/Chart.js) remain subject to their respective licenses.
