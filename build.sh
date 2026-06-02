#!/bin/bash
set -e

IDENTITY="Developer ID Application: Isaac Lyons (PK7HCG46US)"
NOTARY_PROFILE="isaac@snowskeleton.net"
APP_NAME="Alima"
BUNDLE_ID="net.snowskeleton.alima"

echo "=== Building ${APP_NAME}.app ==="
rm -rf build dist
python setup.py py2app 2>&1 | tail -3

APP="dist/${APP_NAME}.app"
if [ ! -d "$APP" ]; then
    echo "ERROR: Build failed, ${APP} not found"
    exit 1
fi
echo "Build complete: ${APP}"

# --- Codesign ---
echo ""
echo "=== Signing ==="

# Sign all bundled frameworks, dylibs, and .so files first (deep dependencies)
find "$APP" -type f \( -name "*.dylib" -o -name "*.so" -o -name "*.framework" \) | while read f; do
    codesign --force --sign "$IDENTITY" --timestamp --options runtime "$f" 2>/dev/null || true
done

# Sign any embedded frameworks
find "$APP/Contents/Frameworks" -depth -type d -name "*.framework" 2>/dev/null | while read f; do
    codesign --force --sign "$IDENTITY" --timestamp --options runtime "$f" 2>/dev/null || true
done

# Sign the main executable
codesign --force --sign "$IDENTITY" --timestamp --options runtime \
    --entitlements /dev/stdin "$APP" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>com.apple.security.cs.allow-unsigned-executable-memory</key>
    <true/>
    <key>com.apple.security.cs.allow-jit</key>
    <true/>
    <key>com.apple.security.cs.disable-library-validation</key>
    <true/>
    <key>com.apple.security.network.client</key>
    <true/>
    <key>com.apple.security.files.user-selected.read-write</key>
    <true/>
</dict>
</plist>
EOF

echo "Verifying signature..."
codesign --verify --deep --strict "$APP"
echo "Signature OK"

# --- Notarize ---
echo ""
echo "=== Creating ZIP for notarization ==="
ZIP="dist/${APP_NAME}.zip"
ditto -c -k --keepParent "$APP" "$ZIP"
echo "Created ${ZIP} ($(du -h "$ZIP" | cut -f1))"

echo ""
echo "=== Submitting for notarization ==="
xcrun notarytool submit "$ZIP" \
    --keychain-profile "$NOTARY_PROFILE" \
    --wait

echo ""
echo "=== Stapling ticket ==="
xcrun stapler staple "$APP"

echo ""
echo "=== Creating final distributable ZIP ==="
DIST_ZIP="dist/${APP_NAME}-signed.zip"
rm -f "$DIST_ZIP"
ditto -c -k --keepParent "$APP" "$DIST_ZIP"
echo ""
echo "Done! Distributable: ${DIST_ZIP} ($(du -h "$DIST_ZIP" | cut -f1))"
