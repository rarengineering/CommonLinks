// Starts the FastAPI backend for E2E tests with a fresh temp data directory
// and one admin user. Called by playwright.config.ts (webServer).
import { spawn, spawnSync } from 'node:child_process'
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = fileURLToPath(new URL('../../', import.meta.url))
const venvPython = process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python'
const python = process.env.PYTHON ?? path.join(repoRoot, venvPython)

const env = {
  ...process.env,
  DATA_DIR: mkdtempSync(path.join(tmpdir(), 'commonlinks-e2e-')),
  JWT_SECRET: 'e2e-only-secret-that-is-at-least-32-bytes-long',
  COOKIE_SECURE: 'false',
  BCRYPT_ROUNDS: '4',
  ADMIN_PASSWORD: process.env.E2E_ADMIN_PASSWORD,
}

const created = spawnSync(
  python,
  ['-m', 'backend.cli', 'create-admin', '--username', process.env.E2E_ADMIN_USERNAME],
  { cwd: repoRoot, env, stdio: 'inherit' },
)
if (created.status !== 0) process.exit(created.status ?? 1)

const server = spawn(
  python,
  ['-m', 'uvicorn', 'backend.main:create_app', '--factory', '--port', process.env.BACKEND_PORT],
  { cwd: repoRoot, env, stdio: 'inherit' },
)

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => server.kill(signal))
}
server.on('exit', (code) => process.exit(code ?? 0))
