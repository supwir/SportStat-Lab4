# Run from any location; script always uses its own folder.
# Publishes this self-contained Lab4 project to supwir/SportStat-Lab4.
# Does not touch the previous supwir/SportStat repository or its Docker volumes.
$ErrorActionPreference = 'Stop'
$RepoFullName = 'supwir/SportStat-Lab4'
$RemoteUrl = 'https://github.com/supwir/SportStat-Lab4.git'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $Root

function Git {
    & git @args
    if ($LASTEXITCODE -ne 0) { throw ('Git command failed: git ' + ($args -join ' ')) }
}
function Gh {
    & gh @args
    if ($LASTEXITCODE -ne 0) { throw ('GitHub CLI command failed: gh ' + ($args -join ' ')) }
}

foreach ($tool in @('git','gh')) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        if ($tool -eq 'gh') {
            throw 'GitHub CLI is not installed. Run: winget install --id GitHub.cli -e ; then open a new PowerShell.'
        }
        throw 'Git for Windows not found. Install Git for Windows and open a new PowerShell.'
    }
}
if (-not ((Test-Path 'server') -and (Test-Path 'client') -and (Test-Path '.gitignore'))) {
    throw 'Expected an extracted SportStat-Lab4 project (server/, client/, .gitignore).'
}

# Authentication. Do not create the repository under an unintended account.
$account = (& gh api user --jq '.login')
if ($LASTEXITCODE -ne 0) {
    throw 'Sign in to GitHub: gh auth login --hostname github.com --web'
}
$account = [string]($account | Select-Object -First 1)
if ($account.Trim() -ne 'supwir') {
    throw "Active GitHub account is '$account'. Switch to supwir: gh auth login --hostname github.com --web ; gh auth switch -u supwir"
}

# Fail rather than accidentally re-point an existing different Git repository.
if (-not (Test-Path -LiteralPath '.git')) {
    Git init -b main
} else {
    $branchName = (& git branch --show-current)
    if ($branchName.Trim() -ne 'main') {
        throw "The current branch is '$branchName'. Switch to main before publishing."
    }
}
$remotes = @(& git remote)
if ($remotes -contains 'origin') {
    $existingOrigin = [string](& git remote get-url origin)
    if ($existingOrigin.Trim() -ne $RemoteUrl) {
        throw "Existing origin '$existingOrigin' differs from '$RemoteUrl'. The script will not overwrite it."
    }
}

# Protect secrets and generated files. Use Git's own ignore rules.
$secretNames = @(& git ls-files --cached | Where-Object {
    $_ -match '(^|/)\.env($|\.)' -and $_ -notmatch '(^|/)\.env\.example$'
})
if ($secretNames.Count -gt 0) {
    throw 'Potential .env secrets are already tracked. Remove them from the Git index before publishing.'
}
Git add -A
$staged = @(& git diff --cached --name-only)
$secrets = @($staged | Where-Object {
    $_ -match '(^|/)\.env($|\.)' -and $_ -notmatch '(^|/)\.env\.example$'
})
if ($secrets.Count -gt 0) {
    throw "Secret-related file staged: $($secrets -join ', '). Stopped before commit."
}
& git diff --cached --quiet
if ($LASTEXITCODE -eq 1) {
    Git commit -m 'feat: initial SportStat Lab4 implementation'
} elseif ($LASTEXITCODE -ne 0) {
    throw 'git diff --cached failed.'
}

# Check that a repository with the chosen name is not pointing elsewhere.
try {
    $view = (& gh repo view $RepoFullName --json nameWithOwner)
    $repoExists = ($LASTEXITCODE -eq 0)
} catch {
    $repoExists = $false
}
if (-not $repoExists) {
    Write-Host "Creating private repository $RepoFullName ..." -ForegroundColor Cyan
    Gh repo create $RepoFullName --private --description 'SportStat Lab4: React + FastAPI + PostgreSQL' --disable-issues
}
if (-not ($remotes -contains 'origin')) {
    Git remote add origin $RemoteUrl
}
# Configure gh as the credential helper when necessary.
Gh auth setup-git
Git push -u origin main
Write-Host "Published: https://github.com/$RepoFullName" -ForegroundColor Green
Write-Host 'Original repository supwir/SportStat was not changed.' -ForegroundColor Green
