# Run once on the Windows PC used for rehearsal. Uses the current user's trust store.
$ErrorActionPreference = 'Stop'
$server = '5.253.233.218'
$base = "https://${server}:8443"
$expected = '16:06:D3:42:B2:9E:F8:98:FA:40:7D:6F:1A:BD:77:C3:6B:B0:E8:3F:E2:87:69:1F:52:AC:7B:15:83:AA:F5:D7'

function Get-CertificateHash($certificate) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        return [BitConverter]::ToString($sha.ComputeHash($certificate.RawData)).Replace('-', ':')
    } finally {
        $sha.Dispose()
    }
}

try {
    if (-not (Test-NetConnection $server -Port 8443 -InformationLevel Quiet)) {
        throw 'This PC cannot reach TCP 8443. Check the provider inbound firewall and the rehearsal proxy.'
    }
    $trusted = Get-ChildItem Cert:\CurrentUser\Root |
        Where-Object { (Get-CertificateHash $_) -eq $expected } | Select-Object -First 1
    if (-not $trusted) {
        $file = [IO.Path]::GetTempFileName()
        try {
            & scp "root@${server}:/root/berjaya-backup/berjaya-rehearsal-ca.crt" $file
            if ($LASTEXITCODE -ne 0) { throw 'SCP could not retrieve the rehearsal CA using your VPS login.' }
            $cert = [Security.Cryptography.X509Certificates.X509Certificate2]::new($file)
            if ((Get-CertificateHash $cert) -ne $expected) { throw 'The certificate fingerprint differs from the VPS handover.' }
            Import-Certificate -FilePath $file -CertStoreLocation Cert:\CurrentUser\Root | Out-Null
        } finally {
            Remove-Item -LiteralPath $file -ErrorAction SilentlyContinue
        }
    }
    $ping = Invoke-RestMethod "$base/api/method/ping" -TimeoutSec 15
    if ($ping.message -ne 'pong') { throw 'HTTPS connected but the rehearsal backend did not return pong.' }
    Write-Host 'Windows HTTPS check passed. Sign in to complete browser acceptance.'
    Start-Process "$base/berjaya"
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    Read-Host 'Press Enter to close'
    exit 1
}
