#!/bin/bash
# 金窝 (Goldnest) - FPK 打包脚本（可复现）
# 用法: bash scripts/pack-fpk.sh [version] [platform]
#   version  默认 4.1.1
#   platform 默认 arm（可选 x86）
# 产物: dist/goldnest-<version>-<platform>.fpk
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SRC_DIR="${REPO_DIR}/goldnest"
VERSION="${1:-4.1.1}"
PLATFORM="${2:-arm}"
APP_NAME="goldnest"
mkdir -p "${REPO_DIR}/dist"
OUTPUT="${REPO_DIR}/dist/${APP_NAME}-${VERSION}-${PLATFORM}.fpk"

STAGE="$(mktemp -d /tmp/fpk-stage.XXXXXX)"
trap 'rm -rf "${STAGE}"' EXIT

echo "=== 打包 ${APP_NAME} ${VERSION} (${PLATFORM}) ==="
echo "源目录: ${SRC_DIR}"
echo "暂存区: ${STAGE}"

[ -f "${SRC_DIR}/manifest" ] || { echo "缺少 manifest" >&2; exit 1; }
[ -f "${SRC_DIR}/app/server/server.py" ] || { echo "缺少 server.py" >&2; exit 1; }
[ -f "${SRC_DIR}/app/www/pages/index.html" ] || { echo "缺少 index.html" >&2; exit 1; }

# ---------- 1. 组装 app.tgz 内容（载荷） ----------
PAY="${STAGE}/payload"
mkdir -p "${PAY}"
cp -R "${SRC_DIR}/app/server" "${PAY}/server"
cp -R "${SRC_DIR}/app/ui"     "${PAY}/ui"
mkdir -p "${PAY}/www/pages"
cp "${SRC_DIR}/app/www/pages/index.html" "${PAY}/www/pages/index.html"
for asset in favicon.svg favicon.ico apple-touch-icon.png; do
    if [ -f "${SRC_DIR}/app/www/${asset}" ]; then
        cp "${SRC_DIR}/app/www/${asset}" "${PAY}/www/${asset}"
    fi
done
cp -R "${SRC_DIR}/config" "${PAY}/config"
chmod +x "${PAY}/server/server.py"

# 版本号写入载荷（前端左下角显示的就是这个值）
printf '{"version":"%s"}\n' "${VERSION}" > "${PAY}/www/version.json"
# 同时注入到页面 meta：页面在 /pages/ 下，相对路径取 version.json 会命中 SPA 回退拿到 HTML，
# 所以主来源做成打包期静态注入，运行时零请求。
python3 - "${PAY}/www/pages/index.html" "${VERSION}" <<'PYINJECT'
import sys
path, ver = sys.argv[1], sys.argv[2]
s = open(path, encoding='utf-8').read()
marker = '<meta name="app-version" content="">'
if marker in s:
    s = s.replace(marker, '<meta name="app-version" content="%s">' % ver, 1)
elif 'name="app-version"' not in s:
    raise SystemExit('页面缺少 app-version 占位 meta')
open(path, 'w', encoding='utf-8').write(s)
PYINJECT
grep -q "name=\"app-version\" content=\"${VERSION}\"" "${PAY}/www/pages/index.html" \
  || { echo "版本号注入失败" >&2; exit 1; }

# 一致性：ui 图标同时放一份到 www 之外不用；此处仅校验
[ -s "${PAY}/ui/images/icon_256.png" ] || { echo "UI 图标缺失" >&2; exit 1; }

# ---------- 2. 打 app.tgz（固定 mtime，保证可复现） ----------
APP_TGZ="${STAGE}/app.tgz"
( cd "${PAY}" && find . -exec touch -t 202601010000 {} + 2>/dev/null || true )
# 路径不带 ./ 前缀，并禁用 macOS 扩展属性以防打包进 ._* 文件
( cd "${PAY}" && COPYFILE_DISABLE=1 tar czf "${APP_TGZ}" --owner=0 --group=0 config server ui www )
CHECKSUM="$(md5 -q "${APP_TGZ}" 2>/dev/null || md5sum "${APP_TGZ}" | awk '{print $1}')"
echo "app.tgz md5 = ${CHECKSUM}"

# ---------- 3. 组装 fpk 外层 ----------
OUT="${STAGE}/out"
mkdir -p "${OUT}"
cp -R "${SRC_DIR}/cmd" "${OUT}/cmd"
cp -R "${SRC_DIR}/config" "${OUT}/config"
mkdir -p "${OUT}/wizard"
cp "${SRC_DIR}/ICON.PNG" "${OUT}/ICON.PNG"
cp "${SRC_DIR}/ICON_256.PNG" "${OUT}/ICON_256.PNG"
cp "${APP_TGZ}" "${OUT}/app.tgz"
chmod +x "${OUT}/cmd/"*

# manifest：写入版本、平台与 checksum
sed -e "s/^version  *=.*/version               = ${VERSION}/" \
    -e "s/^platform  *=.*/platform              = ${PLATFORM}/" \
    -e "s/^checksum  *=.*/checksum              = ${CHECKSUM}/" \
    "${SRC_DIR}/manifest" > "${OUT}/manifest"

echo "--------- manifest ---------"
cat "${OUT}/manifest"
echo "----------------------------"

# ---------- 4. 打 fpk ----------
( cd "${OUT}" && COPYFILE_DISABLE=1 tar czf "${OUTPUT}" manifest ICON.PNG ICON_256.PNG cmd config wizard app.tgz )

echo ""
echo "产物: ${OUTPUT}"
ls -l "${OUTPUT}"
SHA256="$(shasum -a 256 "${OUTPUT}" 2>/dev/null | awk '{print $1}' || sha256sum "${OUTPUT}" | awk '{print $1}')"
printf '%s  %s\n' "${SHA256}" "$(basename "${OUTPUT}")" > "${OUTPUT}.sha256"
echo "md5: $(md5 -q "${OUTPUT}" 2>/dev/null || md5sum "${OUTPUT}" | awk '{print $1}')"
echo "sha256: ${SHA256}"
