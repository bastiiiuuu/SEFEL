param(
 [Parameter(Mandatory)][string]$ConfigPath,
 [Parameter(Mandatory)][string]$Destination,
 [Parameter(Mandatory)][string]$ClientExecutable,
 [Parameter(Mandatory)][string]$DumpExecutable,
 [Parameter(Mandatory)][string]$ExpectedSchema,
 [long]$MinimumFreeBytes=2147483648
)
$ErrorActionPreference='Stop';$ProgressPreference='SilentlyContinue'
$dir=$Destination;$log=Join-Path $dir 'backup-events.log';$previous=$null
try {
 if($MinimumFreeBytes -lt 0){throw 'Margen de espacio inválido'}
 $config=Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json
 if($config.host -ne '127.0.0.1' -or $config.database -ne $ExpectedSchema -or $config.user -eq 'root' -or [int]$config.port -lt 1 -or [int]$config.port -gt 65535){throw 'Configuración inesperada'}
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
 try{[IO.File]::AppendAllText($log,([DateTime]::UtcNow.ToString('o')+" ERROR`n"),[Text.Encoding]::UTF8)}catch{}
 exit 1
}
