#!/bin/bash
# Build the native macOS menu-bar app bundle (zzodrive.app).
#
# Prerequisites:
#   - PyInstaller bundle already built at dist/zzodrive (run `pyinstaller zzodrive.spec`)
#   - Xcode command line tools (swiftc, codesign, iconutil, sips)
#
# Output: dist/zzodrive.app
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
HERE="$ROOT/packaging/macos"
DIST="$ROOT/dist"
SERVER_DIR="$DIST/zzodrive"
APP="$DIST/zzodrive.app"
VERSION="$(cd "$ROOT" && .venv/bin/python -c 'from zzodrive.version import VERSION; print(VERSION)' 2>/dev/null || echo "3.1.0")"

if [ ! -x "$SERVER_DIR/zzodrive" ]; then
    echo "error: $SERVER_DIR/zzodrive not found; build the PyInstaller bundle first" >&2
    exit 1
fi

echo "==> Compiling menu-bar launcher"
mkdir -p "$ROOT/build/macos"
swiftc -O -swift-version 5 \
    -framework AppKit \
    "$HERE/MenuBarApp.swift" \
    -o "$ROOT/build/macos/zzoDrive"

echo "==> Creating app bundle $APP"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources/server"
cp "$ROOT/build/macos/zzoDrive" "$APP/Contents/MacOS/zzoDrive"
chmod +x "$APP/Contents/MacOS/zzoDrive"

# Server payload
cp "$SERVER_DIR/zzodrive" "$APP/Contents/Resources/server/zzodrive"
cp -R "$SERVER_DIR/_internal" "$APP/Contents/Resources/server/_internal"
chmod +x "$APP/Contents/Resources/server/zzodrive"

# Info.plist with the real version
sed "s/3\.1\.0/$VERSION/g" "$HERE/Info.plist" > "$APP/Contents/Info.plist"

# Icon: reuse the web app icon and build a proper .icns
ICON_SRC="$ROOT/zzodrive/web/static/images/icon-1024.png"
if [ ! -f "$ICON_SRC" ]; then
    ICON_SRC="$ROOT/zzodrive/web/static/images/icon-512.png"
fi
if [ -f "$ICON_SRC" ]; then
    echo "==> Building AppIcon.icns"
    ICONSET="$ROOT/build/macos/AppIcon.iconset"
    rm -rf "$ICONSET"
    mkdir -p "$ICONSET"
    for size in 16 32 128 256 512; do
        sips -z "$size" "$size" "$ICON_SRC" --out "$ICONSET/icon_${size}x${size}.png" >/dev/null
        sips -z "$((size * 2))" "$((size * 2))" "$ICON_SRC" --out "$ICONSET/icon_${size}x${size}@2x.png" >/dev/null
    done
    iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/AppIcon.icns"
fi

# Menu-bar template icon
if [ -f "$HERE/MenuBarIcon.png" ]; then
    cp "$HERE/MenuBarIcon.png" "$APP/Contents/Resources/MenuBarIcon.png"
fi

# Ad-hoc sign so Gatekeeper/LaunchServices treat the bundle as a valid app.
echo "==> Ad-hoc signing"
codesign --force --deep --sign - "$APP" >/dev/null 2>&1 || true

echo "==> Done: $APP"
