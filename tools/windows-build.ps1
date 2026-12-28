# Shared .NET Framework build. No SDK download, machine-wide install or PATH changes.
function New-ManagerExecutable {
    param([string] $Stage, [string] $Output, [string[]] $Source, [string[]] $Extra = @(),
          [string] $Target = 'winexe')
    $sourceRoot = Split-Path -Parent $PSScriptRoot
    $framework = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
    $libraries = @('mscorlib', 'System', 'System.Core', 'System.Drawing', 'System.Windows.Forms',
                   'System.IO.Compression', 'System.IO.Compression.FileSystem')
    $options = @('/nologo', "/target:$Target", '/platform:x64', '/optimize+', '/codepage:65001',
                 "/out:$Output") + $Extra + $Source
    # Prefer the installed Roslyn compiler for byte-identical rebuilds. Keep the
    # original .NET Framework target and the inbox compiler as a no-SDK fallback.
    $dotnet = Get-Command dotnet.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    $roslyn = $null
    if ($dotnet) {
        foreach ($sdk in (& $dotnet.Source --list-sdks)) {
            if ($sdk -match '^([0-9.]+) \[(.+)\]$') {
                $compiler = Join-Path $Matches[2] "$($Matches[1])\Roslyn\bincore\csc.dll"
                if (Test-Path -LiteralPath $compiler -PathType Leaf) { $roslyn = $compiler }
            }
        }
    }
    if ($roslyn) {
        $references = foreach ($name in $libraries) {
            "/reference:$framework\$name.dll"
        }
        & $dotnet.Source $roslyn /noconfig /nostdlib+ /deterministic+ "/pathmap:$stage=/_/obj,$sourceRoot=/_/src" @references @options
    } else {
        $references = foreach ($name in $libraries) { "/reference:$framework\$name.dll" }
        & (Join-Path $framework 'csc.exe') /noconfig /nostdlib+ @references @options
    }
    if ($LASTEXITCODE -ne 0) { throw "Compilation failed for $Output" }
}

function New-ManagerIcon {
    param([string] $Stage)
    $encoder = Join-Path $Stage 'AppIcon.exe'
    $icon = Join-Path $Stage 'Manager.ico'
    $framework = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
    $references = foreach ($assembly in 'System.Xml', 'System.Xml.Linq', 'WPF\WindowsBase', 'WPF\PresentationCore') {
        "/reference:$framework\$assembly.dll"
    }
    New-ManagerExecutable -Stage $Stage -Output $encoder -Source (Join-Path $PSScriptRoot 'AppIcon.cs') -Target exe -Extra $references
    & $encoder $icon (Join-Path (Split-Path -Parent $PSScriptRoot) 'ui\mark.svg')
    if ($LASTEXITCODE -ne 0) { throw 'Icon encoding failed.' }
}
