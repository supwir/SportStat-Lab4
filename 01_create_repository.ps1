# SportStat Lab4: first publication to a separate GitHub repository.
# Does NOT require GitHub CLI (gh). Requires Git for Windows.
# FIRST create an empty PRIVATE repository named SportStat-Lab4 under supwir:
# https://github.com/new
# Do not initialize with README, .gitignore or LICENSE.
# Run this script from any location; it operates in its own folder.

$ErrorActionPreference = 'Continue'
# Git warnings on stderr (e.g. LF/CRLF) must not terminate PowerShell 5.1.
$RepoName = 'supwir/SportStat-Lab4'
$ExpectedOrigin = 'https://github.com/supwir/SportStat-Lab4.git'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $Root

$GitCommand = Get-Command git.exe -CommandType Application -ErrorAction SilentlyContinue
if (-not $GitCommand) {
    throw 'Git for Windows not found. Install Git, reopen PowerShell, and try again.'
}
$script:GitExe = $GitCommand.Source

function Invoke-SafeGit {
    param([string[]] $Arguments)
    & $script:GitExe @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw ('Git command failed: git ' + ($Arguments -join ' '))
    }
}

if (-not ((Test-Path -LiteralPath 'server') -and
          (Test-Path -LiteralPath 'client') -and
          (Test-Path -LiteralPath '.gitignore'))) {
    throw 'Put this script into the extracted SportStat-Lab4 folder (with server/, client/, .gitignore).'
}

Write-Host 'Publishing ONLY the separate SportStat-Lab4 project.' -ForegroundColor Cyan
Write-Host 'Before proceeding, an EMPTY private GitHub repository must exist:' -ForegroundColor Yellow
Write-Host 'https://github.com/new  -> Owner: supwir; Name: SportStat-Lab4' -ForegroundColor Yellow
Write-Host 'GitHub CLI (gh) is NOT required.' -ForegroundColor Green

if (-not (Test-Path -LiteralPath '.git')) {
    Invoke-SafeGit -Arguments @('init','-b','main')
}
$CurrentBranch = [string](& $script:GitExe branch --show-current)
if ($LASTEXITCODE -ne 0) { throw 'Unable to determine current branch.' }
if ($CurrentBranch.Trim() -ne 'main') {
    throw "Current branch is '$CurrentBranch' instead of 'main'. This script will not change branches automatically."
}

$Remotes = @(& $script:GitExe remote)
if ($LASTEXITCODE -ne 0) { throw 'Unable to list Git remotes.' }
if ($Remotes -contains 'origin') {
    $Origin = [string](& $script:GitExe remote get-url origin)
    if ($LASTEXITCODE -ne 0) { throw 'Unable to read origin.' }
    if ($Origin.Trim() -ne $ExpectedOrigin) {
        throw "Origin points to '$Origin', not '$ExpectedOrigin'. No changes were made to origin."
    }
} else {
    Invoke-SafeGit -Arguments @('remote','add','origin',$ExpectedOrigin)
}

# Never stage .env or other local secret files.
$TrackedFiles = @(& $script:GitExe ls-files --cached)
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect tracked files.' }
$SecretPattern = '(^|[/\\])\.env($|\.)'
$AllowedPattern = '(^|[/\\])\.env\.example$'
$Secrets = @($TrackedFiles | Where-Object { $_ -match $SecretPattern -and $_ -notmatch $AllowedPattern })
if ($Secrets.Count -gt 0) {
    throw "Sensitive files are already tracked: $($Secrets -join ', '). Remove them from the index before pushing."
}

Invoke-SafeGit -Arguments @('add','-A')
$Staged = @(& $script:GitExe diff --cached --name-only)
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect staged files.' }
$Secrets = @($Staged | Where-Object { $_ -match $SecretPattern -and $_ -notmatch $AllowedPattern })
if ($Secrets.Count -gt 0) {
    throw "Sensitive files were staged: $($Secrets -join ', '). Stopped before commit."
}

& $script:GitExe diff --cached --quiet
$DiffCode = $LASTEXITCODE
if ($DiffCode -eq 1) {
    Invoke-SafeGit -Arguments @('commit','-m','feat: initial SportStat Lab4 implementation')
} elseif ($DiffCode -ne 0) {
    throw 'Unable to inspect staged differences.'
}

Write-Host "Pushing to $ExpectedOrigin ..." -ForegroundColor Cyan
& $script:GitExe push -u origin main
if ($LASTEXITCODE -ne 0) {
    throw "Push failed. Check that supwir/SportStat-Lab4 exists, you are signed in as supwir, and the repository is empty. The commit remains on your computer. After fixing access, run: git push -u origin main"
}

Write-Host 'Success! Project is published at:' -ForegroundColor Green
Write-Host 'https://github.com/supwir/SportStat-Lab4' -ForegroundColor Green
Write-Host 'The original supwir/SportStat repository was not touched.' -ForegroundColor Green
