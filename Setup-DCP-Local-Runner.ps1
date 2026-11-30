# Prepares Runner credentials and Gateway trust in one recoverable transaction.
# This persists configuration only; it does not enroll a live Runner or enable execution.
[CmdletBinding()]
param(
    [ValidatePattern('^[a-z0-9_.:-]{1,100}$')]
    [string]$WorkerId = 'windows-local-01',
    [string[]]$TrustedRepository = @()
)

$ErrorActionPreference = 'Stop'
if (-not $env:LOCALAPPDATA) {
    throw 'LOCALAPPDATA is not available for this Windows account.'
}

$python = Get-Command py.exe -ErrorAction SilentlyContinue
if (-not $python) {
    throw 'Python Launcher (py.exe) is required for recoverable protected bootstrap. Install the DCP Python runtime, then retry.'
}

$repositoryPattern = '^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$'
$workerPattern = '^[a-z0-9_.:-]{1,100}$'
$dataDir = Join-Path $env:LOCALAPPDATA 'DCP'
$existingDataDir = Get-Item -LiteralPath $dataDir -Force -ErrorAction SilentlyContinue

if ($null -ne $existingDataDir -and
    ((($existingDataDir.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) -or
     -not $existingDataDir.PSIsContainer)) {
    throw 'Local DCP data directory is not a regular directory.'
}

$isNewDataDir = ($null -eq $existingDataDir)
if ($isNewDataDir) {
    New-Item -ItemType Directory -Path $dataDir -Force | Out-Null
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    & icacls.exe $dataDir /inheritance:r /grant:r "$($identity):(OI)(CI)(M)" '*S-1-5-18:(OI)(CI)(F)' '*S-1-5-32-544:(OI)(CI)(F)' | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not establish a restricted ACL on the new local DCP data directory.'
    }
}

$verifiedDataDir = Get-Item -LiteralPath $dataDir -Force
if ((($verifiedDataDir.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) -or
    -not $verifiedDataDir.PSIsContainer) {
    throw 'Local DCP data directory resolved to a reparse point or non-directory.'
}
$directoryAcl = (& icacls.exe $dataDir) -join [Environment]::NewLine
if ($LASTEXITCODE -ne 0 -or $directoryAcl -match 'Everyone|Authenticated Users|BUILTIN\\Users') {
    throw 'Local DCP data directory has a broad or unverifiable ACL.'
}

$credentialFile = Join-Path $dataDir 'runner-tokens.json'
$settingsFile = Join-Path $dataDir 'gateway-local-settings.json'
$previousPythonPath = $env:PYTHONPATH
$state = $null
$tokenMap = @{}
$allowedRepositoryMap = @{}
$settingsFileExists = $false

try {
    $env:PYTHONPATH = $PSScriptRoot
    Push-Location $PSScriptRoot
    try {
        $stateLines = & $python.Source -3 -m tools.protected_bootstrap_transaction read-state --directory $dataDir
        if ($LASTEXITCODE -ne 0) {
            throw 'Protected Runner/Gateway state recovery or read failed.'
        }
        try {
            $state = ($stateLines -join [Environment]::NewLine) | ConvertFrom-Json -ErrorAction Stop
        } catch {
            throw 'Protected Runner/Gateway state returned invalid JSON.'
        }
    } finally {
        Pop-Location
    }

    if ($null -eq $state -or $null -eq $state.runner_tokens -or
        $state.runner_tokens -isnot [pscustomobject]) {
        throw 'Existing Runner credential state must be a JSON object.'
    }

    $seenTokens = New-Object 'System.Collections.Generic.HashSet[string]'
    foreach ($property in $state.runner_tokens.PSObject.Properties) {
        if ($property.Name -notmatch $workerPattern -or
            $property.Value -isnot [string] -or
            $property.Value.Length -lt 32 -or
            $property.Value.Length -gt 256) {
            throw 'Existing Runner credential state contains an invalid entry.'
        }
        if (-not $seenTokens.Add($property.Value)) {
            throw 'Existing Runner credentials must be unique per worker.'
        }
        $tokenMap[$property.Name] = $property.Value
    }
    if ($tokenMap.Count -gt 16) {
        throw 'Existing Runner credential state exceeds the 16-worker limit.'
    }

    if ($null -ne $state.gateway_settings) {
        $existingSettings = $state.gateway_settings
        if ($existingSettings -isnot [pscustomobject] -or
            @($existingSettings.PSObject.Properties).Count -ne 1 -or
            $null -eq $existingSettings.PSObject.Properties['allowed_repositories'] -or
            $existingSettings.allowed_repositories -isnot [System.Array]) {
            throw 'Existing local Gateway settings state has an invalid schema.'
        }
        if ($existingSettings.allowed_repositories.Count -gt 20) {
            throw 'Existing local Gateway repository allowlist exceeds 20 entries.'
        }

        $settingsFileExists = $true
        $seenRepositories = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
        foreach ($repository in @($existingSettings.allowed_repositories)) {
            if ($repository -isnot [string] -or
                $repository -notmatch $repositoryPattern -or
                @($repository.Split('/')) -contains '.' -or
                @($repository.Split('/')) -contains '..' -or
                -not $seenRepositories.Add($repository)) {
                throw 'Existing local Gateway allowlist contains an invalid or duplicate repository.'
            }
            $allowedRepositoryMap[$repository] = $repository
        }
    }

    $requestedRepositories = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    foreach ($repository in $TrustedRepository) {
        if ($repository -notmatch $repositoryPattern -or
            @($repository.Split('/')) -contains '.' -or
            @($repository.Split('/')) -contains '..') {
            throw "Invalid trusted repository name: $repository"
        }
        if (-not $requestedRepositories.Add($repository)) {
            throw 'Trusted repository entries must be unique (case-insensitive).'
        }

        $matchingKeys = @($allowedRepositoryMap.Keys | Where-Object {
            [string]::Equals($_, $repository, [StringComparison]::OrdinalIgnoreCase)
        })
        if ($matchingKeys.Count -gt 0 -and
            -not [string]::Equals($matchingKeys[0], $repository, [StringComparison]::Ordinal)) {
            throw 'Trusted repository name casing must match the existing Gateway allowlist exactly.'
        }
        $allowedRepositoryMap[$repository] = $repository
    }

    if ($allowedRepositoryMap.Count -gt 20) {
        throw 'The local Gateway repository allowlist is limited to 20 repositories.'
    }

    if (-not $tokenMap.ContainsKey($WorkerId)) {
        if ($tokenMap.Count -ge 16) {
            throw 'The local Runner credential state already contains 16 workers.'
        }
        $bytes = New-Object byte[] 48
        $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
        try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
        $tokenMap[$WorkerId] = [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
    }

    $orderedTokens = [ordered]@{}
    foreach ($key in ($tokenMap.Keys | Sort-Object)) {
        $orderedTokens[$key] = $tokenMap[$key]
    }

    $settings = $null
    if ($settingsFileExists -or $allowedRepositoryMap.Count -gt 0) {
        $orderedRepositories = @($allowedRepositoryMap.Keys | Sort-Object)
        $settings = [ordered]@{
            allowed_repositories = $orderedRepositories
        }
    }

    $payload = [ordered]@{
        runner_tokens = $orderedTokens
        gateway_settings = $settings
    }
    $payloadJson = ConvertTo-Json -InputObject $payload -Compress -Depth 10

    Push-Location $PSScriptRoot
    try {
        $payloadJson | & $python.Source -3 -m tools.protected_bootstrap_transaction commit-state --directory $dataDir
        if ($LASTEXITCODE -ne 0) {
            throw 'Protected Runner/Gateway transaction did not commit.'
        }
    } finally {
        Pop-Location
    }
} finally {
    $env:PYTHONPATH = $previousPythonPath
}

Write-Host "Local Runner credential prepared for worker '$WorkerId'."
Write-Host "Credential file: $credentialFile"
Write-Host 'The token is stored with a restricted ACL and was not displayed.'
if ($allowedRepositoryMap.Count -gt 0) {
    Write-Host ('Approved repositories: ' + (($allowedRepositoryMap.Keys | Sort-Object) -join ', '))
}
Write-Host 'Runner credentials and Gateway settings were committed as one recoverable transaction.'
Write-Host 'Restart the DCP local stack so the Gateway loads the committed state.'
