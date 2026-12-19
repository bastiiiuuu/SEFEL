param(
    [Parameter(Mandatory)][string]$Origin,
    [switch]$DebugBuild,
    [ValidateSet('aarch64', 'x86_64')][string]$Target = 'aarch64'
)
$ErrorActionPreference = 'Stop'
if ($Target -ne 'aarch64' -and -not $DebugBuild) {
    throw 'El destino de emulador solo se admite para pruebas de depuración.'
}
$uri = $null
if (-not [Uri]::TryCreate($Origin, [UriKind]::Absolute, [ref]$uri) -or
    $uri.Scheme -ne 'https' -or $uri.IsLoopback -or $uri.UserInfo -or
    $uri.AbsolutePath -ne '/' -or $uri.Query -or $uri.Fragment -or
    $uri.Host -like '*.invalid') {
    throw 'Indica el origen HTTPS central aprobado, sin ruta, consulta ni credenciales.'
}
$server = $uri.GetLeftPart([UriPartial]::Authority)
$oldApi = $env:VITE_API_BASE_URL
$oldProfile = $env:VITE_BUILD_PROFILE
$oldRustFlags = $env:CARGO_ENCODED_RUSTFLAGS
$config = Join-Path ([IO.Path]::GetTempPath()) ("sefel-android-" + [Guid]::NewGuid() + '.json')
$desktop = Split-Path $PSScriptRoot -Parent
Push-Location $desktop
try {
    $env:VITE_API_BASE_URL = "$server/v1"
    $env:VITE_BUILD_PROFILE = 'production'
    # Android devices may use 16 KB memory pages. NDK 27 otherwise links
    # native libraries with 4 KB LOAD alignment.
    $pageAlignmentFlags = @('-C', 'link-arg=-Wl,-z,max-page-size=16384') -join [char]31
    $env:CARGO_ENCODED_RUSTFLAGS = if ($oldRustFlags) { "$oldRustFlags$([char]31)$pageAlignmentFlags" } else { $pageAlignmentFlags }
    $json = (Get-Content 'src-tauri/tauri.conf.json' -Raw).Replace('https://sefel.example.invalid', $server)
    $overlay = $json | ConvertFrom-Json -AsHashtable
    $overlay.app.security.capabilities = @(
        @{
            identifier = 'central-production'
            windows = @('main')
            permissions = @('core:default', @{
                identifier = 'http:default'
                allow = @(@{url = $server}, @{url = "$server/*"})
            })
        },
        @{
            identifier = 'android-document-export'
            platforms = @('android')
            windows = @('main')
            permissions = @('dialog:allow-save', 'fs:allow-write-file', 'fs:allow-read-file')
        }
    )
    $overlay | ConvertTo-Json -Depth 30 | Set-Content $config -Encoding utf8
    $buildArgs = @('tauri', 'android', 'build', '--target', $Target, '--apk', '--ci', '--config', $config)
    if ($DebugBuild) { $buildArgs += '--debug' }
    & npx @buildArgs
    if ($LASTEXITCODE -ne 0) { throw "Compilación Android fallida ($LASTEXITCODE)." }
} finally {
    Pop-Location
    Remove-Item -LiteralPath $config -ErrorAction SilentlyContinue
    $env:VITE_API_BASE_URL = $oldApi
    $env:VITE_BUILD_PROFILE = $oldProfile
    $env:CARGO_ENCODED_RUSTFLAGS = $oldRustFlags
}
