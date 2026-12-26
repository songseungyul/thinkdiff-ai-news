param(
    [int]$Hours = 24,
    [switch]$SkipRun
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

if (-not $SkipRun) {
    Write-Host "[1/3] Running Horizon briefing generator (--hours $Hours)..." -ForegroundColor Cyan
    uv run horizon --hours $Hours
    if ($LASTEXITCODE -ne 0) {
        throw "Horizon run failed with exit code $LASTEXITCODE"
    }
}

Write-Host "[2/3] Checking updated GitHub Pages posts..." -ForegroundColor Cyan
git add docs/_posts/
$changes = git diff --cached --name-only -- docs/_posts/

if (-not $changes) {
    Write-Host "No new or updated posts under docs/_posts/. Skipping commit and push." -ForegroundColor Yellow
    exit 0
}

$today = Get-Date -Format "yyyy-MM-dd"
Write-Host "[3/3] Committing and pushing daily briefing ($today) to origin/main..." -ForegroundColor Cyan
git commit -m "docs: daily briefing $today"
if ($LASTEXITCODE -ne 0) {
    throw "git commit failed with exit code $LASTEXITCODE"
}

git push origin main
if ($LASTEXITCODE -ne 0) {
    throw "git push failed with exit code $LASTEXITCODE"
}

Write-Host "Done! GitHub Pages will rebuild shortly at: https://songseungyul.github.io/thinkdiff-ai-news/" -ForegroundColor Green
