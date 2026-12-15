param(
 [Parameter(Mandatory)][string]$ConfigPath,
 [Parameter(Mandatory)][string]$Destination,
 [Parameter(Mandatory)][string]$ClientExecutable,
 [Parameter(Mandatory)][string]$DumpExecutable,
 [Parameter(Mandatory)][string]$ExpectedSchema,
 [long]$MinimumFreeBytes=2147483648
)
$ErrorActionPreference='Stop';$ProgressPreference='SilentlyContinue'
function Assert-PrivatePath([string]$Path, [bool]$IsDirectory) {
 $item=Get-Item -LiteralPath $Path -Force
 if($item.PSIsContainer -ne $IsDirectory -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Ruta privada inválida'}
 $acl=Get-Acl -LiteralPath $item.FullName
 if($IsDirectory -and -not $acl.AreAccessRulesProtected){throw 'Destino sin protección de herencia'}
 $sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
 if((New-Object Security.Principal.NTAccount($acl.Owner)).Translate([Security.Principal.SecurityIdentifier]).Value -ne $sid){throw 'Propietario inesperado'}
 $allowed=@($sid,'S-1-5-18','S-1-5-32-544','S-1-3-4')
 foreach($rule in $acl.Access){if($rule.AccessControlType -eq [Security.AccessControl.AccessControlType]::Allow -and $rule.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value -notin $allowed){throw 'Permisos no autorizados'}}
}
$dir=$Destination;$log=Join-Path $dir 'backup-events.log';$previous=$null;$safeLog=$false
try {
 Assert-PrivatePath $dir $true
 if(-not (Test-Path -LiteralPath $log)){
  $stream=[IO.File]::Open($log,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
  try {$acl=Get-Acl -LiteralPath $log; $acl.SetOwner([Security.Principal.WindowsIdentity]::GetCurrent().User); Set-Acl -LiteralPath $log -AclObject $acl} finally {$stream.Dispose()}
 }
 Assert-PrivatePath $log $false
 $fsutil=Join-Path $env:SystemRoot 'System32\fsutil.exe'
 $links=@(& $fsutil hardlink list $log 2>$null)
 if($LASTEXITCODE -ne 0 -or $links.Count -ne 1){throw 'Registro enlazado o no verificable'}
 $safeLog=$true
 Assert-PrivatePath $ConfigPath $false
 if($MinimumFreeBytes -lt 0){throw 'Margen de espacio inválido'}
 $config=Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json
 if($config.host -ne '127.0.0.1' -or $config.database -ne $ExpectedSchema -or $ExpectedSchema -notmatch '^sefel_(2_0_prod|test_[a-z0-9_]+)$' -or [string]::IsNullOrWhiteSpace([string]$config.user) -or [string]::IsNullOrWhiteSpace([string]$config.password) -or $config.user -eq 'root' -or [int]$config.port -lt 1 -or [int]$config.port -gt 65535){throw 'Configuración inesperada'}
 $free=[long](Get-PSDrive -Name ([IO.Path]::GetPathRoot([IO.Path]::GetFullPath($dir)).Substring(0,1))).Free;if($free -lt $MinimumFreeBytes){throw 'Espacio insuficiente'}
 $previous=[Environment]::GetEnvironmentVariable('MYSQL_PWD','Process')
 try {
  [Environment]::SetEnvironmentVariable('MYSQL_PWD',[string]$config.password,'Process')
  $query="SELECT COALESCE(SUM(DATA_LENGTH+INDEX_LENGTH),0) FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_TYPE='BASE TABLE'"
  $ErrorActionPreference='Continue';$output=@(& $ClientExecutable --no-defaults --protocol=tcp --host=127.0.0.1 "--port=$($config.port)" "--user=$($config.user)" --batch --skip-column-names "--database=$($config.database)" "--execute=$query" 2>$null);$rc=$LASTEXITCODE;$ErrorActionPreference='Stop'
  if($rc -ne 0 -or $output.Count -ne 1 -or $output[0] -notmatch '^\d+$'){throw 'Estimación no disponible'}
  $estimate=[decimal]$output[0];if(([decimal]$free-$MinimumFreeBytes) -lt (4*$estimate)){throw 'Espacio insuficiente para el margen'}
 } finally {[Environment]::SetEnvironmentVariable('MYSQL_PWD',$previous,'Process')}
 $result=& (Join-Path $PSScriptRoot 'backup-native-mariadb.ps1') -ConfigPath $configPath -ClientExecutable $ClientExecutable -DumpExecutable $DumpExecutable -Destination $dir -ExpectedSchema $ExpectedSchema
 if($result.Schema -ne $ExpectedSchema -or $result.Bytes -lt 1 -or $result.SHA256 -notmatch '^[0-9a-f]{64}$'){throw 'Resultado no verificable'}
 [IO.File]::AppendAllText($log,([DateTime]::UtcNow.ToString('o')+' OK bytes='+$result.Bytes+' sha256='+$result.SHA256+"`n"),[Text.Encoding]::UTF8)
 exit 0
} catch {
 try{if($safeLog){[IO.File]::AppendAllText($log,([DateTime]::UtcNow.ToString('o')+" ERROR`n"),[Text.Encoding]::UTF8)}}catch{}
 exit 1
}
