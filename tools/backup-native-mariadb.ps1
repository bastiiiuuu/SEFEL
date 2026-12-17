param(
    [Parameter(Mandatory)][string]$ConfigPath,
    [Parameter(Mandatory)][string]$ClientExecutable,
    [Parameter(Mandatory)][string]$DumpExecutable,
    [Parameter(Mandatory)][string]$Destination,
    [Parameter(Mandatory)][string]$ExpectedSchema
)

$ErrorActionPreference = 'Stop'
function Assert-PrivateAcl([string]$Path, [bool]$RequireProtected) {
    $acl = Get-Acl -LiteralPath $Path
    if ($RequireProtected -and -not $acl.AreAccessRulesProtected) {
        throw 'El destino debe tener herencia de permisos desactivada.'
    }
    $currentSid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    $ownerSid = (New-Object Security.Principal.NTAccount($acl.Owner)).Translate([Security.Principal.SecurityIdentifier]).Value
    if ($ownerSid -ne $currentSid) { throw 'La ruta privada no pertenece a la cuenta que ejecuta el respaldo.' }
    $allowed = @($currentSid, 'S-1-5-18', 'S-1-5-32-544', 'S-1-3-4')
    foreach ($rule in $acl.Access) {
        if ($rule.AccessControlType -ne [Security.AccessControl.AccessControlType]::Allow) { continue }
        $sid = $rule.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
        if ($sid -notin $allowed) { throw 'La ruta privada concede permisos a una identidad no autorizada.' }
    }
}
$configFile = Get-Item -LiteralPath $ConfigPath -Force
if ($configFile.PSIsContainer -or ($configFile.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'La configuración debe ser un archivo privado normal.'
}
Assert-PrivateAcl $configFile.FullName $false
try { $config = Get-Content -LiteralPath $configFile.FullName -Raw | ConvertFrom-Json }
catch { throw 'No se pudo leer la configuración privada del respaldo.' }
if ($config.host -ne '127.0.0.1' -or $config.database -ne $ExpectedSchema -or
    $ExpectedSchema -notmatch '^sefel_(2_0_prod|test_[a-z0-9_]+)$' -or
    $config.port -lt 1 -or $config.port -gt 65535 -or
    [string]::IsNullOrWhiteSpace([string]$config.user) -or
    [string]::IsNullOrWhiteSpace([string]$config.password)) {
    throw 'La configuración no identifica una base SEFEL local permitida.'
}
if ($ExpectedSchema -eq 'sefel_2_0_prod' -and $config.user -eq 'root') {
    throw 'El respaldo comercial requiere una cuenta dedicada, distinta de root.'
}
$directory = Get-Item -LiteralPath $Destination -Force
if (-not $directory.PSIsContainer -or ($directory.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'El destino debe ser un directorio privado normal.'
}
Assert-PrivateAcl $directory.FullName $true
$name = 'SEFEL-native-' + [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ') + '-' + [Guid]::NewGuid().ToString('N')
$partial = Join-Path $directory.FullName ($name + '.sql.partial')
$sql = Join-Path $directory.FullName ($name + '.sql')
$markerPartial = Join-Path $directory.FullName ($name + '.sha256.partial')
$marker = Join-Path $directory.FullName ($name + '.sha256')
$lockPath = Join-Path $directory.FullName '.sefel-native-backup.lock'
$previousPassword = [Environment]::GetEnvironmentVariable('MYSQL_PWD', 'Process')
$ownsPartial = $false
$ownsMarker = $false
$lockHandle = $null
try {
    if ((Test-Path -LiteralPath $lockPath) -and ((Get-Item -LiteralPath $lockPath -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'La reserva de respaldo no puede ser un enlace.'
    }
    try { $lockHandle = [IO.File]::Open($lockPath, [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None) }
    catch { throw 'Ya existe un respaldo en curso o no se pudo reservar el destino.' }
    [Environment]::SetEnvironmentVariable('MYSQL_PWD', [string]$config.password, 'Process')
    $query = "SELECT COUNT(*),COALESCE(SUM(ENGINE IS NULL OR ENGINE <> 'InnoDB'),0)," +
        "(SELECT COUNT(DISTINCT PRIVILEGE_TYPE) FROM information_schema.SCHEMA_PRIVILEGES " +
        "WHERE GRANTEE=CONCAT(QUOTE(SUBSTRING_INDEX(CURRENT_USER(),'@',1)),'@',QUOTE(SUBSTRING_INDEX(CURRENT_USER(),'@',-1))) " +
        "AND TABLE_SCHEMA='$ExpectedSchema' AND PRIVILEGE_TYPE IN ('SELECT','SHOW VIEW','TRIGGER','EVENT','SHOW CREATE ROUTINE')) " +
        "FROM information_schema.TABLES WHERE TABLE_SCHEMA='$ExpectedSchema' AND TABLE_TYPE='BASE TABLE'"
    $clientArguments = @('--no-defaults', '--protocol=tcp', '--host=127.0.0.1', "--port=$($config.port)",
        "--user=$($config.user)", '--batch', '--skip-column-names', "--execute=$query")
    $ErrorActionPreference = 'Continue'
    $engineRows = @(& $ClientExecutable @clientArguments 2>$null)
    $preflightResult = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($preflightResult -ne 0 -or $engineRows.Count -ne 1 -or
        $engineRows[0] -notmatch '^(\d+)\s+(\d+)\s+(\d+)$' -or [int]$Matches[1] -lt 1 -or
        [int]$Matches[2] -ne 0 -or [int]$Matches[3] -ne 5) {
        throw 'No se pudieron comprobar InnoDB y las cinco concesiones directas requeridas; no se generó el respaldo.'
    }
    $reservation = [IO.File]::Open($partial, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
    $ownsPartial = $true
    $reservation.Dispose()
    $arguments = @('--no-defaults', '--protocol=tcp', '--host=127.0.0.1', "--port=$($config.port)",
        "--user=$($config.user)", '--single-transaction', '--skip-lock-tables', '--no-tablespaces',
        '--hex-blob', '--triggers', '--routines', '--events',
        "--ignore-table-data=$ExpectedSchema.worker_password_resets", "--result-file=$partial", $ExpectedSchema)
    $ErrorActionPreference = 'Continue'
    & $DumpExecutable @arguments 2>$null | Out-Null
    $result = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($result -ne 0 -or -not (Test-Path -LiteralPath $partial -PathType Leaf) -or
        (Get-Item -LiteralPath $partial).Length -eq 0) {
        throw "El volcado MariaDB falló (código $result). No se publicó un respaldo."
    }
    $digest = (Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash.ToLowerInvariant()
    $markerStream = [IO.File]::Open($markerPartial, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
    $ownsMarker = $true
    try {
        $bytes = [Text.Encoding]::ASCII.GetBytes($digest + "`n")
        $markerStream.Write($bytes, 0, $bytes.Length)
        $markerStream.Flush($true)
    } finally { $markerStream.Dispose() }
    Move-Item -LiteralPath $partial -Destination $sql
    $ownsPartial = $false
    Move-Item -LiteralPath $markerPartial -Destination $marker
    $ownsMarker = $false
    [pscustomobject]@{ Schema = $ExpectedSchema; File = $sql; Bytes = (Get-Item -LiteralPath $sql).Length; SHA256 = $digest }
} finally {
    [Environment]::SetEnvironmentVariable('MYSQL_PWD', $previousPassword, 'Process')
    if ($ownsPartial) { Remove-Item -LiteralPath $partial -Force -ErrorAction SilentlyContinue }
    if ($ownsMarker) { Remove-Item -LiteralPath $markerPartial -Force -ErrorAction SilentlyContinue }
    if ($null -ne $lockHandle) { $lockHandle.Dispose() }
}
