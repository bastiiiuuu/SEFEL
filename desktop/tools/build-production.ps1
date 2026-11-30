param([Parameter(Mandatory)][string]$Origin)
$ErrorActionPreference = 'Stop'
$uri = $null
if (-not [Uri]::TryCreate($Origin, [UriKind]::Absolute, [ref]$uri) -or
    $uri.Scheme -ne 'https' -or $uri.IsLoopback -or $uri.UserInfo -or
    $uri.AbsolutePath -ne '/' -or $uri.Query -or $uri.Fragment -or
    $uri.Host -like '*.invalid') {
    throw 'Indica el origen HTTPS central aprobado, sin ruta, consulta ni credenciales.'
}
$server = $uri.GetLeftPart([UriPartial]::Authority)
$env:VITE_API_BASE_URL = "$server/v1"
$env:VITE_BUILD_PROFILE = 'production'
$desktop = Split-Path $PSScriptRoot -Parent
$config = Join-Path ([IO.Path]::GetTempPath()) ("sefel-tauri-" + [Guid]::NewGuid() + ".json")
Push-Location $desktop
try {
    $base = Get-Content 'src-tauri/tauri.conf.json' -Raw
    $overlay = $base.Replace('https://sefel.example.invalid', $server) | ConvertFrom-Json -AsHashtable
    $overlay.app.security.capabilities = @(@{
        identifier = 'central-production'
        windows = @('main')
        permissions = @('core:default', @{
            identifier = 'http:default'
            allow = @(@{url = $server}, @{url = "$server/*"})
        })
    })
    $overlay | ConvertTo-Json -Depth 30 | Set-Content $config -Encoding utf8
    & npx tauri build --config $config --target x86_64-pc-windows-gnu
    if ($LASTEXITCODE -ne 0) { throw "Compilación Tauri fallida ($LASTEXITCODE)." }
} finally {
    Pop-Location
    Remove-Item -LiteralPath $config -ErrorAction SilentlyContinue
    Remove-Item Env:VITE_API_BASE_URL,Env:VITE_BUILD_PROFILE -ErrorAction SilentlyContinue
}
