# Install git pre-push hook for AI log submission (Windows PowerShell).
# Run once after cloning: powershell -ExecutionPolicy Bypass -File scripts\setup_hooks.ps1

$ErrorActionPreference = 'Stop'

$HookFile = '.git/hooks/pre-push'

# Git on Windows runs hooks via Git Bash, so the hook body must be bash.
$HookBody = @'
#!/usr/bin/env bash
# Pre-push: sweep recent Antigravity / Gemini prompts, then submit AI logs.
bash scripts/_pyrun.sh scripts/log_antigravity.py --auto || true
bash scripts/_pyrun.sh scripts/submit_log.py || true
exit 0
'@

# Write LF line endings and UTF-8 *without* BOM. Windows PowerShell 5.1's `Set-Content -Encoding UTF8` adds a BOM,
# and this .ps1 is stored with CRLF: a BOM before `#!` makes Git skip the hook ("cannot spawn .git/hooks/pre-push"),
# CRLF turns the shebang into "bash<CR>" - either way pushes succeed but AI logs are never submitted.
$HookPath = Join-Path (Get-Location).Path $HookFile
[System.IO.File]::WriteAllText($HookPath, ($HookBody -replace "`r`n", "`n") + "`n", (New-Object System.Text.UTF8Encoding($false)))
Write-Host "[ai-log] Git pre-push hook installed."

if (-not (Test-Path .ai-log)) { New-Item -ItemType Directory -Path .ai-log | Out-Null }
if (-not (Test-Path .ai-log/.gitkeep)) { New-Item -ItemType File -Path .ai-log/.gitkeep | Out-Null }

Write-Host "[ai-log] Setup complete. Configure AI_LOG_SERVER in your .env file."
