param([Parameter(Mandatory)][string]$FilePath)

$ErrorActionPreference = 'Stop'
$root = $env:SOVEREIGN_WINDOWS_SIGN_OUTPUT
$publisher = $env:SOVEREIGN_WINDOWS_PUBLISHER_SUBJECT
$verifier = $env:SOVEREIGN_WINDOWS_SIGN_VERIFIER
$file = Get-Item -LiteralPath $FilePath
if (!$IsWindows -or !$root -or !$publisher -or !$verifier -or $file.PSIsContainer -or
    $file.DirectoryName -ne $root -or $file.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) {
    throw 'The signature checker requires a regular file in the protected Windows signing stage'
}

# Inno can give the uninstaller a temporary extension before embedding it.
$kind = if ($file.Name -match '\Auninst\.e(?:32|64)\.tmp\z') { 'uninstaller' } else { 'installer' }
$verificationFile = Join-Path $root ("verify-$kind.exe")
try {
    [System.IO.File]::Copy($file.FullName, $verificationFile)
    $arguments = @('verify', '/pa', '/all', '/tw', "`"$verificationFile`"")
    $verification = Start-Process -FilePath $verifier -ArgumentList $arguments -Wait -PassThru -NoNewWindow
    if ($verification.ExitCode -ne 0) { throw 'Windows SDK signature or timestamp verification failed' }

    $signature = Get-AuthenticodeSignature -LiteralPath $verificationFile
    if ($signature.Status -ne 'Valid' -or $signature.SignatureType -ne 'Authenticode' -or
        !$signature.TimeStamperCertificate -or $signature.SignerCertificate.Subject -cne $publisher) {
        throw 'An embedded signature from the enrolled publisher with a trusted timestamp is required'
    }
    $receipt = [ordered]@{
        sha256 = (Get-FileHash -LiteralPath $verificationFile -Algorithm SHA256).Hash
        publisher = $signature.SignerCertificate.Subject
        signer = $signature.SignerCertificate.Thumbprint
        timestampSigner = $signature.TimeStamperCertificate.Thumbprint
    }
    $receipt | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $root "$kind.json") -Encoding utf8
} finally {
    if (Test-Path -LiteralPath $verificationFile) {
        Remove-Item -LiteralPath $verificationFile -Force
    }
}
