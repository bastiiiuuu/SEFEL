# Inventario de solo lectura para la consola administrativa de SEFEL.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = 'C:\SEFEL'
$proxyPath = Join-Path $root 'config\Caddyfile'
$lines = Get-Content -LiteralPath $proxyPath
$routes = @($lines | ForEach-Object {
    if ($_ -match '^\s*reverse_proxy\s+(127\.0\.0\.1|localhost):(\d+)\s*$') {
        [int]$Matches[2]
    }
})
if ($routes.Count -eq 0) { throw 'No se reconocieron upstreams locales de SEFEL.' }

function PrivateFileEvidence($path) {
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) {
        return [ordered]@{ Present = $false }
    }
    $acl = Get-Acl -LiteralPath $path
    $broadAllow = @($acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier]) |
        Where-Object {
            $_.AccessControlType -eq 'Allow' -and
            $_.IdentityReference.Value -in 'S-1-1-0', 'S-1-5-11', 'S-1-5-32-545'
        }).Count
    [ordered]@{ Present = $true; InheritanceProtected = $acl.AreAccessRulesProtected; BroadAllowEntries = $broadAllow }
}

$backends = foreach ($port in ($routes | Sort-Object -Unique)) {
    $listener = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
    $result = [ordered]@{ Port = $port; Addresses = @($listener.LocalAddress) }
    if (!$listener.Count) { [pscustomobject]$result; continue }
    $proc = Get-CimInstance Win32_Process -Filter ("ProcessId={0}" -f $listener[0].OwningProcess)
    $prefix = $root + '\'
    if (!$proc.ExecutablePath -or !$proc.ExecutablePath.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)) {
        $result['ScopedProcess'] = $false
        [pscustomobject]$result
        continue
    }
    $result['ScopedProcess'] = $true
    $result['BinarySha256'] = (Get-FileHash -LiteralPath $proc.ExecutablePath).Hash
    $result['TotpConfigured'] = $false
    if ($proc.CommandLine -match '(?:^|\s)--admin-totp-key\s+(?:"([^"]+)"|(\S+))') {
        $keyPath = if ($Matches[1]) { $Matches[1] } else { $Matches[2] }
        if ($keyPath.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)) {
            $result['TotpConfigured'] = $true
            $result['TotpFileAcl'] = PrivateFileEvidence $keyPath
        }
    }
    $result['AutomaticCodes'] = $proc.CommandLine -match '(?:^|\s)--automatic-codes(?:\s|$)'
    if ($proc.CommandLine -match '(?:^|\s)--maria-config\s+(?:"([^"]+)"|(\S+))') {
        $file = if ($Matches[1]) { $Matches[1] } else { $Matches[2] }
        if ($file.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)) {
            $db = Get-Content -LiteralPath $file -Raw | ConvertFrom-Json
            if ($db.database -match '^sefel_(?:[a-z0-9_]+)$' -and $db.host -in '127.0.0.1','localhost') {
                $result['DatabaseSchema'] = $db.database
                $result['DatabaseAddresses'] = @(Get-NetTCPConnection -LocalPort ([int]$db.port) -State Listen -ErrorAction SilentlyContinue |
                    Select-Object -ExpandProperty LocalAddress -Unique)
                $result['DatabaseUsesRoot'] = $db.user -eq 'root'
                $result['DatabaseCredentialPresent'] = [bool]$db.password
                $result['DatabaseConfigAcl'] = PrivateFileEvidence $file
            }
        }
    }
    if ($proc.CommandLine -match '(?:^|\s)--state\s+(?:"([^"]+)"|(\S+))') {
        $statePath = if ($Matches[1]) { $Matches[1] } else { $Matches[2] }
        if ($statePath.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)) {
            $result['SessionFileAcl'] = PrivateFileEvidence $statePath
            $log = Join-Path (Split-Path $statePath -Parent) 'server.log'
            if (Test-Path -LiteralPath $log -PathType Leaf) {
                $result['ErrorLinesInLast200'] = @(Get-Content -LiteralPath $log -Tail 200 |
                    Where-Object { $_ -match '(?i)^ERROR:|Traceback' }).Count
                $result['LastLogWriteUtc'] = (Get-Item -LiteralPath $log).LastWriteTimeUtc
            }
        }
    }
    [pscustomobject]$result
}

$tasks = @(Get-ScheduledTask -TaskName 'SEFEL*' | ForEach-Object {
    $info = $_ | Get-ScheduledTaskInfo
    [ordered]@{ Name = $_.TaskName; State = [string]$_.State; LastRun = $info.LastRunTime;
        LastResult = $info.LastTaskResult; TriggerTypes = @($_.Triggers | ForEach-Object { $_.CimClass.CimClassName });
        LocalService = $_.Principal.UserId -match '^(?:NT AUTHORITY\\)?(?:LOCAL SERVICE|SERVICIO LOCAL|S-1-5-19)$' }
})
[ordered]@{
    TimestampUtc = [DateTime]::UtcNow
    ProxyConfigSha256 = (Get-FileHash -LiteralPath $proxyPath).Hash
    ProxyAdminOff = [bool]($lines -match '^\s*admin\s+off\s*$')
    ProxyCertificateFiles = [bool]($lines -match '^\s*tls\s+\S+\s+\S+')
    ProxyHttpsListeners = @(Get-NetTCPConnection -LocalPort 443 -State Listen -ErrorAction SilentlyContinue |
        Where-Object { (Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).Path -like "$root\app\caddy.exe" } |
        Select-Object -ExpandProperty LocalAddress -Unique)
    Backends = @($backends)
    Tasks = $tasks
    LatestBackupDirectories = @(Get-ChildItem -LiteralPath (Join-Path $root 'backups') -Directory -Filter 'comercial-verificado-*' |
        Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 3 -ExpandProperty LastWriteTimeUtc)
} | ConvertTo-Json -Depth 7
