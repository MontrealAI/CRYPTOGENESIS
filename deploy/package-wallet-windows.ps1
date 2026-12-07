[CmdletBinding(DefaultParameterSetName = 'Candidate')]
param(
    [Parameter(Mandatory)][string]$Stage,
    [Parameter(Mandatory)][string]$Output,
    [Parameter(Mandatory)][string]$Filename,
    [Parameter(Mandatory)][string]$Version,
    [Parameter(Mandatory)][string]$Compiler,
    [Parameter(Mandatory, ParameterSetName = 'Release')][switch]$Release,
    [Parameter(Mandatory, ParameterSetName = 'Release')][string]$SignCommand,
    [Parameter(Mandatory, ParameterSetName = 'Release')][string]$SignTool,
    [Parameter(Mandatory, ParameterSetName = 'Release')][string]$PublisherSubject,
    [Parameter(Mandatory, ParameterSetName = 'Release')][string]$PolicyPin
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$PSNativeCommandArgumentPassing = 'Standard'
$Stage = (Resolve-Path -LiteralPath $Stage).Path
New-Item -ItemType Directory -Path $Output -Force | Out-Null
$Output = (Resolve-Path -LiteralPath $Output).Path
$recipe = Join-Path $PSScriptRoot 'wallet-desktop.iss'
$arguments = @("/DStage=$Stage", "/DFilename=$Filename", "/DAppVersion=$Version")
$asset = "$Filename.exe"
if ($PSCmdlet.ParameterSetName -eq 'Candidate') {
    & $Compiler @arguments "/DOutput=$Output" $recipe
    if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath (Join-Path $Output $asset) -PathType Leaf)) {
        throw 'Installer compilation failed'
    }
    return
}

if (!$Release -or !$IsWindows) { throw 'Run release signing explicitly on protected Windows' }
if ($Filename -notmatch '\ASOVEREIGN-WALLET-[0-9a-f]{12}-windows-x64\z') {
    throw 'Select the enrolled Windows wallet release filename'
}
if ($SignCommand -cnotmatch '\s\$f\s*\z' -or $PublisherSubject.Trim().Length -eq 0) {
    throw 'Provide the protected signing command ending in $f and the enrolled publisher subject'
}
$metadata = Get-Content -LiteralPath (Join-Path $Stage 'desktop-release.json') -Raw | ConvertFrom-Json
if ($PolicyPin -cnotmatch '\A[0-9a-f]{96}:[0-9a-f]{96}\z' -or $metadata.policy_pin -cne $PolicyPin -or
    $metadata.target -cne 'windows-x64' -or $metadata.source -cnotmatch '\A[0-9a-f]{40}\z' -or
    $Filename -cne "SOVEREIGN-WALLET-$($metadata.source.Substring(0, 12))-windows-x64" -or
    !(Test-Path -LiteralPath (Join-Path $Stage 'update-policy.json') -PathType Leaf)) {
    throw 'The staged release must match the enrolled Windows target, source and update policy pin'
}
if (Test-Path -LiteralPath (Join-Path $Output $asset)) {
    throw 'Select a fresh output directory for the signed installer'
}
if (![System.IO.Path]::IsPathFullyQualified($SignTool)) {
    throw 'Provide the absolute Windows SDK SignTool path'
}
$verifier = (Resolve-Path -LiteralPath $SignTool).Path
$stageOutput = Join-Path $Output ('.sign-' + [guid]::NewGuid().ToString('N'))
$environmentBefore = @{}
$environment = @{
    SOVEREIGN_WINDOWS_SIGN_OUTPUT = $stageOutput
    SOVEREIGN_WINDOWS_SIGN_VERIFIER = $verifier
    SOVEREIGN_WINDOWS_PUBLISHER_SUBJECT = $PublisherSubject
}
try {
    New-Item -ItemType Directory -Path $stageOutput | Out-Null
    foreach ($name in $environment.Keys) {
        $environmentBefore[$name] = [Environment]::GetEnvironmentVariable($name)
        [Environment]::SetEnvironmentVariable($name, $environment[$name])
    }
    $pwsh = (Join-Path $PSHOME 'pwsh.exe').Replace('$', '$$')
    $audit = (Join-Path $PSScriptRoot 'verify-wallet-windows-signature.ps1').Replace('$', '$$')
    $auditCommand = '$q{0}$q -NoLogo -NoProfile -NonInteractive -File $q{1}$q -FilePath $f' -f $pwsh, $audit
    & $Compiler @arguments "/DOutput=$stageOutput" '/DWalletSigning' "--signtool=wallet-sign=$SignCommand" `
        "--signtool=wallet-audit=$auditCommand" $recipe
    if ($LASTEXITCODE -ne 0) { throw 'Signed installer compilation failed' }

    $signed = Join-Path $stageOutput $asset
    $installer = Get-Content -LiteralPath (Join-Path $stageOutput 'installer.json') -Raw | ConvertFrom-Json
    $uninstaller = Get-Content -LiteralPath (Join-Path $stageOutput 'uninstaller.json') -Raw | ConvertFrom-Json
    if ((Get-FileHash -LiteralPath $signed -Algorithm SHA256).Hash -cne $installer.sha256 -or
        $installer.publisher -cne $PublisherSubject -or $uninstaller.publisher -cne $PublisherSubject -or
        $uninstaller.sha256 -cnotmatch '\A[0-9A-F]{64}\z') {
        throw 'The signing receipts do not match the enrolled installer and uninstaller'
    }
    [System.IO.File]::Move($signed, (Join-Path $Output $asset))
    [ordered]@{ installer = $installer; uninstaller = $uninstaller } | ConvertTo-Json -Depth 4
} finally {
    foreach ($name in $environmentBefore.Keys) {
        [Environment]::SetEnvironmentVariable($name, $environmentBefore[$name])
    }
    if (Test-Path -LiteralPath $stageOutput) {
        Remove-Item -LiteralPath $stageOutput -Recurse -Force
    }
}
