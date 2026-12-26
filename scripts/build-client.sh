#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../client"
npm install
npm run build
npm run tauri build
