# Hermes Studio

Two-part autonomous AI operating system:
- **`host/`** — Mac Mini Host Daemon (FastAPI, AsyncIO, PTY, git checkpoints, macOS computer control, live screen stream, SQLite memory, cron scheduler).
- **`client/`** — Cross-Platform Desktop App (Tauri v2, React 19, TypeScript, Tailwind CSS, Lucide Icons, `xterm.js`).
- **`shared/`** — Canonical WebSocket wire protocol schema & TypeScript types.
- **`scripts/`** — Mac Mini installer (`install-mac-host.sh`) & client builder (`build-client.sh`).
- **`.github/workflows/`** — Release pipeline for macOS `.dmg`, Windows `.exe`/`.msi`, and Linux `.AppImage`/`.deb`.

## Quick Start

### 1. Mac Mini Host
```bash
chmod +x scripts/install-mac-host.sh
./scripts/install-mac-host.sh
```
Or run locally without installing `launchd`:
```bash
cd host
python3 -m pip install -r requirements.txt
python3 -m uvicorn hermes_host.main:app --host 0.0.0.0 --port 8765
```

### 2. Laptop Client (Dev / Build)
```bash
cd client
npm install
npm run dev        # Vite web preview
npm run tauri build # Native installer (.dmg / .exe / .AppImage)
```
