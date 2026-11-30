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

$project = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonCommand = if ($env:DCP_PYTHON) {
    Get-Item -LiteralPath $env:DCP_PYTHON -ErrorAction Stop
} else {
    Get-Command python.exe -ErrorAction SilentlyContinue
}
if ($null -eq $pythonCommand) {
    throw 'Python runtime was not found. Set DCP_PYTHON or add python.exe to PATH.'
}
$python = if ($pythonCommand.Source) { $pythonCommand.Source } else { $pythonCommand.FullName }
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Configured Python runtime is not a regular file.'
}

$dataDir = Join-Path $env:LOCALAPPDATA 'DCP'
$existingDataDir = Get-Item -LiteralPath $dataDir -Force -ErrorAction SilentlyContinue
if ($null -ne $existingDataDir -and
    ((($existingDataDir.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) -or
     -not $existingDataDir.PSIsContainer)) {
    throw 'Local DCP data directory is not a regular directory.'
}
New-Item -ItemType Directory -Path $dataDir -Force | Out-Null

Push-Location $project
try {
    # DACL preparation is performed through retained NTFS handles, never icacls/path ACL mutation.
    & $python -m tools.protected_bootstrap_transaction prepare-directory --directory $dataDir
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not securely prepare the local DCP data directory.'
    }

    $stateOutput = & $python -m tools.protected_bootstrap_transaction read-state --directory $dataDir
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not read protected local DCP bootstrap state.'
    }
    $stateJson = ($stateOutput -join [Environment]::NewLine)
    $state = $stateJson | ConvertFrom-Json

    $tokenMap = @{}
    $seenTokens = New-Object 'System.Collections.Generic.HashSet[string]'
    if ($null -ne $state.runner_tokens) {
        foreach ($property in $state.runner_tokens.PSObject.Properties) {
            if ($property.Name -notmatch '^[a-z0-9_.:-]{1,100}$' -or
                $property.Value -isnot [string] -or
                $property.Value.Length -lt 32 -or
                $property.Value.Length -gt 256) {
                throw 'Existing Runner credential state contains an invalid entry.'
            }
            if ($tokenMap.ContainsKey($property.Name) -or -not $seenTokens.Add($property.Value)) {
                throw 'Existing Runner credential state contains duplicate worker credentials.'
            }
            $tokenMap[$property.Name] = $property.Value
        }
    }

    $allowedRepositoryMap = @{}
    if ($null -ne $state.gateway_settings) {
        if ($state.gateway_settings -isnot [pscustomobject] -or
            @($state.gateway_settings.PSObject.Properties).Count -ne 1 -or
            $null -eq $state.gateway_settings.PSObject.Properties['allowed_repositories'] -or
            $state.gateway_settings.allowed_repositories -isnot [System.Array]) {
            throw 'Existing local Gateway settings have an invalid schema.'
        }
        foreach ($repository in @($state.gateway_settings.allowed_repositories)) {
            if ($repository -isnot [string] -or
                $repository -notmatch '^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$' -or
                @($repository.Split('/')) -contains '.' -or
                @($repository.Split('/')) -contains '..') {
                throw 'Existing local Gateway allowlist contains an invalid repository.'
            }
            if ($allowedRepositoryMap.ContainsKey($repository)) {
                throw 'Existing local Gateway allowlist contains duplicate repository names.'
            }
            $allowedRepositoryMap[$repository] = $repository
        }
    }

    foreach ($repository in $TrustedRepository) {
        if ($repository -notmatch '^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$' -or
            @($repository.Split('/')) -contains '.' -or
            @($repository.Split('/')) -contains '..') {
            throw "Invalid trusted repository name: $repository"
        }
        $matchingKey = @($allowedRepositoryMap.Keys | Where-Object { $_ -ieq $repository })
        if ($matchingKey.Count -gt 0 -and $matchingKey[0] -cne $repository) {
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
    if ($null -ne $state.gateway_settings -or $allowedRepositoryMap.Count -gt 0) {
        $settings = [ordered]@{
            allowed_repositories = @($allowedRepositoryMap.Keys | Sort-Object)
        }
    }
    $payload = [ordered]@{
        runner_tokens = $orderedTokens
        gateway_settings = $settings
    }
    $json = ConvertTo-Json -InputObject $payload -Compress -Depth 5
    # Python decodes utf-8-sig so Windows PowerShell 5.1 native-pipe BOM is accepted.
    $json | & $python -m tools.protected_bootstrap_transaction commit-state --directory $dataDir
    if ($LASTEXITCODE -ne 0) {
        throw 'Protected Runner/Gateway bootstrap transaction failed; inspect the recovery journal.'
    }

    Write-Host "Local Runner credential prepared for worker '$WorkerId'."
    Write-Host "Protected data directory: $dataDir"
    Write-Host 'The token is stored with a verified restricted ACL and was not displayed.'
    if ($allowedRepositoryMap.Count -gt 0) {
        Write-Host ("Approved public repositories: " + (($allowedRepositoryMap.Keys | Sort-Object) -join ', '))
    }
    Write-Host 'Restart the DCP local stack so the Gateway loads the Runner credentials and repository allowlist.'
} finally {
    Pop-Location
}
