# Run from the SportStat-Lab4 folder after 01_create_repository.ps1.
# Polls tracked/unignored source files every 5 s; commits and pushes after 15 s of inactivity.
# Stop with Ctrl+C. Does not run when PowerShell is closed.
$ErrorActionPreference = 'Stop'
$repo = (Get-Location).Path
Set-Location $repo
$pollSeconds = 5
$quietSeconds = 15

if (-not (Test-Path (Join-Path $repo '.git'))) { throw 'Run 01_create_repository.ps1 first.' }
$origin = & git remote get-url origin 2>$null
if (($LASTEXITCODE -ne 0) -or ($origin.Trim() -ne 'https://github.com/supwir/SportStat-Lab4.git')) {
    throw 'Origin is not supwir/SportStat-Lab4. Check git remote -v before automatic publishing.'
}

function Get-Snapshot {
    # Git provides tracked and untracked non-ignored files; .env and dependencies are excluded.
    $paths = @(& git -c core.quotepath=false ls-files --cached --others --exclude-standard)
    $lines = foreach ($path in ($paths | Sort-Object -Unique)) {
        $fullPath = Join-Path $repo $path
        if (Test-Path -LiteralPath $fullPath -PathType Leaf) {
            $item = Get-Item -LiteralPath $fullPath
            "$path`:$($item.Length)`:$($item.LastWriteTimeUtc.Ticks)"
        } else { "$path`:deleted" }
    }
    return ($lines -join "`n")
}
function Has-Changes {
    $status = @(& git status --porcelain --untracked-files=normal)
    if ($LASTEXITCODE -ne 0) { throw 'git status failed.' }
    return ($status.Count -gt 0)
}

$snapshot = Get-Snapshot
$lastChanged = Get-Date
Write-Host 'Watching SportStat for edits. Commits are pushed to supwir/SportStat-Lab4. Ctrl+C to stop.' -ForegroundColor Green
while ($true) {
    Start-Sleep -Seconds $pollSeconds
    $next = Get-Snapshot
    if ($next -cne $snapshot) {
        $snapshot = $next
        $lastChanged = Get-Date
        continue
    }
    if (-not (Has-Changes)) { continue }
    if (((Get-Date) - $lastChanged).TotalSeconds -lt $quietSeconds) { continue }

    # Never include .env, even if it was previously tracked.
    $trackedSecrets = @(& git ls-files | Where-Object { $_ -match '(^|/|\\)\.env($|\.)' -and $_ -notmatch '(^|/|\\)\.env\.example$' })
    if ($trackedSecrets.Count -gt 0) {
        Write-Warning "Tracked secrets found. Automatic push paused: $($trackedSecrets -join ', ')"
        $lastChanged = Get-Date
        continue
    }
    & git add -A
    if ($LASTEXITCODE -ne 0) { Write-Warning 'git add failed'; $lastChanged = Get-Date; continue }
    $stagedSecrets = @(& git diff --cached --name-only | Where-Object { $_ -match '(^|/|\\)\.env($|\.)' -and $_ -notmatch '(^|/|\\)\.env\.example$' })
    if ($stagedSecrets.Count -gt 0) {
        Write-Warning "Sensitive files staged. Push paused: $($stagedSecrets -join ', ')"
        $lastChanged = Get-Date
        continue
    }
    & git diff --cached --quiet
    if ($LASTEXITCODE -eq 0) { continue }
    if ($LASTEXITCODE -ne 1) { Write-Warning 'git diff error'; continue }

    $message = 'auto: save SportStat changes ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
    & git commit -m $message
    if ($LASTEXITCODE -eq 0) {
        & git push origin main
        if ($LASTEXITCODE -eq 0) { Write-Host "Published: $message" -ForegroundColor Green }
        else { Write-Warning 'Push failed. Commit is stored locally; check access/network, then git push origin main.' }
    } else { Write-Warning 'Commit failed. Check git status.' }
    $snapshot = Get-Snapshot
    $lastChanged = Get-Date
}
