param(
    [Parameter(Mandatory)][string]$BuildDirectory,
    [Parameter(Mandatory)][string]$Destination
)
$ErrorActionPreference = 'Stop'
$build = (Get-Item -LiteralPath $BuildDirectory).FullName
$inputs = foreach ($name in 'sefel.exe', 'WebView2Loader.dll') {
    $file = Get-Item -LiteralPath (Join-Path $build $name)
    if ($file.PSIsContainer -or $file.Length -eq 0) {
        throw "Archivo de compilación inválido: $name."
    }
    $file.FullName
}
if ([IO.Path]::GetExtension($Destination) -ne '.zip') {
    throw 'El destino debe tener extensión .zip.'
}
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
if (Test-Path -LiteralPath $output) {
    throw 'El portable de destino ya existe.'
}

Add-Type -AssemblyName System.IO.Compression.FileSystem
$temporary = Join-Path ([IO.Path]::GetDirectoryName($output)) ("sefel-portable-" + [Guid]::NewGuid() + '.zip')
try {
    Compress-Archive -LiteralPath $inputs -DestinationPath $temporary
    $zip = [IO.Compression.ZipFile]::OpenRead($temporary)
    try {
        if ($zip.Entries.Count -ne $inputs.Count) {
            throw 'El portable contiene una cantidad inesperada de archivos.'
        }
        foreach ($inputPath in $inputs) {
            $entry = $zip.GetEntry([IO.Path]::GetFileName($inputPath))
            if (!$entry) { throw "Falta un archivo del portable: $inputPath." }
            $stream = $entry.Open()
            try {
                $actual = (Get-FileHash -InputStream $stream -Algorithm SHA256).Hash
                $expected = (Get-FileHash -LiteralPath $inputPath -Algorithm SHA256).Hash
                if ($actual -ne $expected) { throw "No coincide SHA-256: $($entry.Name)." }
            } finally {
                $stream.Dispose()
            }
        }
    } finally {
        $zip.Dispose()
    }
    [IO.File]::Move($temporary, $output)
    Get-FileHash -LiteralPath $output -Algorithm SHA256
} finally {
    if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary }
}
