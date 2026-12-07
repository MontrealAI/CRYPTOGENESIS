param(
    [Parameter(Mandatory)][string]$Stage,
    [Parameter(Mandatory)][string]$Output,
    [Parameter(Mandatory)][string]$Filename,
    [Parameter(Mandatory)][string]$Version,
    [Parameter(Mandatory)][string]$Compiler
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$Stage = (Resolve-Path -LiteralPath $Stage).Path
New-Item -ItemType Directory -Path $Output -Force | Out-Null
$Output = (Resolve-Path -LiteralPath $Output).Path
& $Compiler "/DStage=$Stage" "/DOutput=$Output" "/DFilename=$Filename" "/DAppVersion=$Version" (Join-Path $PSScriptRoot 'wallet-desktop.iss')
if ($LASTEXITCODE -ne 0) { throw 'Installer compilation failed' }
if (!(Test-Path -LiteralPath (Join-Path $Output "$Filename.exe"))) { throw 'Installer was not created' }
