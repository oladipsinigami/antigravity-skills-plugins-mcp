$ErrorActionPreference = "Stop"

python "$PSScriptRoot\sync_backup.py"
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

if (Test-Path (Join-Path $PSScriptRoot ".git")) {
    Write-Host "`n=== git status ==="
    git -C $PSScriptRoot status -s
}
