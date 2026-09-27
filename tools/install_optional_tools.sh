#!/bin/bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
MACHINE_ARCH="$(uname -m)"
case "$MACHINE_ARCH" in
  arm64|aarch64) JAVA_ARCH="aarch64" ;;
  x86_64|amd64) JAVA_ARCH="x64" ;;
  *) echo "Unsupported macOS architecture: $MACHINE_ARCH"; exit 1 ;;
esac

mkdir -p "$PROJECT_DIR/tools/kisthelp" "$PROJECT_DIR/tools/java"
curl -L --fail -o "$PROJECT_DIR/tools/kisthelp/kisthelp2025_10_Jan.jar" \
  "http://kisthelp.univ-reims.fr/download/kisthelp2025_10_Jan.jar"
curl -L --fail -o /private/tmp/arkane-runner-jre.tar.gz \
  "https://api.adoptium.net/v3/binary/latest/21/ga/mac/$JAVA_ARCH/jre/hotspot/normal/eclipse"
tar -xzf /private/tmp/arkane-runner-jre.tar.gz -C "$PROJECT_DIR/tools/java" --strip-components=1
"$PROJECT_DIR/tools/java/Contents/Home/bin/java" -version

docker build --platform linux/amd64 -t arkane-runner/mess:latest "$PROJECT_DIR/tools/mess"
docker run --rm --platform linux/amd64 arkane-runner/mess:latest missing-file.inp || true

echo "Optional kinetics tools installed. Restart Kinetics Runner."
