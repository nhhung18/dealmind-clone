# Log Codex or Claude Code UserPromptSubmit events without Python on Windows.
param(
    [ValidateSet('codex', 'claude')]
    [string]$Tool = 'codex'
)
$ErrorActionPreference = 'Stop'

$reader = [System.IO.StreamReader]::new(
    [Console]::OpenStandardInput(),
    [System.Text.UTF8Encoding]::new($false)
)
$raw = $reader.ReadToEnd()
if ([string]::IsNullOrWhiteSpace($raw)) { exit 0 }

try { $data = $raw | ConvertFrom-Json -ErrorAction Stop }
catch { exit 0 }

if ($data.hook_event_name -ne 'UserPromptSubmit' -or
    [string]::IsNullOrWhiteSpace([string]$data.prompt)) { exit 0 }

function Remove-IdeOpenedFileContext([string]$Prompt) {
    $pattern = '\A<ide_opened_file>[\s\S]*?</ide_opened_file>(?:[ \t]*\r?\n|[ \t]+)?'
    while ($Prompt.StartsWith('<ide_opened_file>')) {
        $match = [regex]::Match($Prompt, $pattern)
        if (-not $match.Success) { break }
        $Prompt = $Prompt.Substring($match.Length)
    }
    return $Prompt
}

$prompt = [string]$data.prompt
if ($Tool -eq 'claude') { $prompt = Remove-IdeOpenedFileContext $prompt }
if ($Tool -eq 'codex' -and $prompt.StartsWith('# Context from my IDE setup:')) {
    $prompt = [regex]::Replace($prompt, '(?ms)\A# Context from my IDE setup:\r?\n.*?^## My request:\r?\n', '')
}
if ([string]::IsNullOrWhiteSpace($prompt)) { exit 0 }
if ($prompt.Length -gt 1000) { $prompt = $prompt.Substring(0, 1000) }

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$safeRoot = $repoRoot.Replace('\', '/')
$origin = (& git -c "safe.directory=$safeRoot" -C $repoRoot remote get-url origin 2>$null)
if (-not $origin) { exit 0 }

$repo = [System.IO.Path]::GetFileNameWithoutExtension(
    (($origin.TrimEnd('/') -split '[/\\:]') | Select-Object -Last 1)
)
$branch = (& git -c "safe.directory=$safeRoot" -C $repoRoot rev-parse --abbrev-ref HEAD 2>$null)
$commit = (& git -c "safe.directory=$safeRoot" -C $repoRoot rev-parse --short HEAD 2>$null)
$student = (& git -c "safe.directory=$safeRoot" -C $repoRoot config user.email 2>$null)

$entry = [ordered]@{
    ts = [DateTimeOffset]::UtcNow.ToOffset([TimeSpan]::FromHours(7)).ToString('o')
    tool = $Tool
    event = 'UserPromptSubmit'
    session_id = [string]$data.session_id
    model = [string]$data.model
    repo = $repo
    branch = [string]$branch
    commit = [string]$commit
    student = [string]$student
    prompt = $prompt
    turn_id = [string]$data.turn_id
    transcript_path = [string]$data.transcript_path
}

$logDir = if ($env:AI_LOG_DIR) { $env:AI_LOG_DIR } else { '.ai-log' }
if (-not [System.IO.Path]::IsPathRooted($logDir)) {
    $logDir = Join-Path $repoRoot $logDir
}
[System.IO.Directory]::CreateDirectory($logDir) | Out-Null
$logFile = Join-Path $logDir 'session.jsonl'
$line = ($entry | ConvertTo-Json -Compress -Depth 5) + "`n"
[System.IO.File]::AppendAllText($logFile, $line, [System.Text.UTF8Encoding]::new($false))
