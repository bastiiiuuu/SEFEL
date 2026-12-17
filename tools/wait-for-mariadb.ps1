param(
    [Parameter(Mandatory)][string]$Executable,
    [Parameter(Mandatory)][string]$Arguments,
    [Parameter(Mandatory)][int]$DatabasePort,
    [ValidateRange(1,1800)][int]$WaitSeconds = 600,
    [ValidateRange(1,30)][int]$RetrySeconds = 3
)
$ErrorActionPreference = 'Stop'
if (-not [IO.Path]::IsPathRooted($Executable) -or -not (Test-Path -LiteralPath $Executable -PathType Leaf)) {
    throw 'El ejecutable de SEFEL no existe o no tiene una ruta absoluta.'
}
if ($DatabasePort -lt 1 -or $DatabasePort -gt 65535) { throw 'Puerto de base inválido.' }
$deadline = [DateTime]::UtcNow.AddSeconds($WaitSeconds)
$ready = $false
while ([DateTime]::UtcNow -lt $deadline) {
    $client = [Net.Sockets.TcpClient]::new()
    try {
        $pending = $client.ConnectAsync('127.0.0.1', $DatabasePort)
        $ready = $pending.Wait(1000) -and $client.Connected
    } catch { $ready = $false } finally { $client.Dispose() }
    if ($ready) { break }
    if ([DateTime]::UtcNow -lt $deadline) { Start-Sleep -Seconds $RetrySeconds }
}
if (-not $ready) { Write-Error 'La base de datos no está disponible en loopback.'; exit 1 }
$process = Start-Process -FilePath $Executable -ArgumentList $Arguments -NoNewWindow -Wait -PassThru
exit $process.ExitCode
