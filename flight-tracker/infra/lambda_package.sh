#!/usr/bin/env bash
set -euo pipefail

LAMBDA_DIR="$(cd "$(dirname "$0")/../lambda" && pwd)"
PACKAGE_DIR="$LAMBDA_DIR/package"

echo "Cleaning package dir..."
rm -rf "$PACKAGE_DIR"
mkdir -p "$PACKAGE_DIR"

echo "Installing dependencies..."
pip install -r "$LAMBDA_DIR/requirements.txt" -t "$PACKAGE_DIR" --quiet

echo "Copying source files..."
cp -r "$LAMBDA_DIR"/*.py "$PACKAGE_DIR/"
cp -r "$LAMBDA_DIR/provider" "$PACKAGE_DIR/"

echo "Done. Package ready at $PACKAGE_DIR"
echo "Now run: cd infra && terraform apply"
