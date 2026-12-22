#!/usr/bin/env bash
set -e

# Use SHA-1 hash to avoid "ambiguous" error from duplicate cert in keychain
IDENTITY="ED497A9615438CF1896229C4B966E4CADEF61E2B"
NOTARY_PROFILE="isaac@snowskeleton.net"
APP_NAME="Alima"

echo "=== Building ${APP_NAME}.app ==="
rm -rf build dist
python setup.py py2app 2>&1 | tail -3

APP="dist/${APP_NAME}.app"
if [ ! -d "$APP" ]; then
    echo "ERROR: Build failed, ${APP} not found"
    exit 1
fi
echo "Build complete: ${APP}"

# --- Sign every executable binary individually, then the bundle ---
echo ""
echo "=== Signing all nested binaries ==="

# Sign every Mach-O binary in the bundle (regardless of extension or permissions)
find "$APP" -type f | while read -r f; do
    if file "$f" | grep -q "Mach-O"; then
        codesign --force --sign "$IDENTITY" --timestamp \
            --entitlements entitlements.plist \
            -o runtime "$f"
    fi
done
echo "  Signed all Mach-O binaries"

echo "=== Signing app bundle ==="
codesign --force --sign "$IDENTITY" --timestamp \
    --entitlements entitlements.plist \
    -o runtime "$APP"

echo ""
echo "=== Verifying ==="
codesign --verify --deep --strict "$APP" 2>&1
echo "codesign: OK"
spctl --assess --type execute -vvv "$APP" 2>&1 || true

# --- Notarize ---
echo ""
echo "=== Creating ZIP for notarization ==="
ZIP="dist/${APP_NAME}.zip"
rm -f "$ZIP"
ditto -c -k --keepParent "$APP" "$ZIP"
echo "Created ${ZIP} ($(du -h "$ZIP" | cut -f1))"

echo ""
echo "=== Submitting for notarization ==="
xcrun notarytool submit "$ZIP" \
    --keychain-profile "$NOTARY_PROFILE" \
    --wait

# --- Staple ---
echo ""
echo "=== Stapling ticket ==="
xcrun stapler staple "$APP"

echo ""
echo "=== Final verification ==="
spctl --assess --type execute -vvv "$APP" 2>&1

# --- Package ---
echo ""
echo "=== Creating final distributable ZIP ==="
DIST_ZIP="dist/${APP_NAME}-signed.zip"
rm -f "$DIST_ZIP"
ditto -c -k --keepParent "$APP" "$DIST_ZIP"
echo ""
echo "Done! Distributable: ${DIST_ZIP} ($(du -h "$DIST_ZIP" | cut -f1))"
