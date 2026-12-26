# On a fresh checkout use -PrepareRuntime -PythonRoot <extracted release>\.runtime.
[CmdletBinding()]
param(
    [switch] $PrepareRuntime,
    [switch] $RuntimeOnly,
    [string] $PythonRoot
)
$ErrorActionPreference = 'Stop'
$runtime = Join-Path $PSScriptRoot '.runtime'

function Copy-RuntimeTree([string] $Source, [string] $Target, [string[]] $Skip) {
    [void][IO.Directory]::CreateDirectory($Target)
    foreach ($item in Get-ChildItem -LiteralPath $Source -Force) {
        if ($item.Name -in $Skip -or $item.Extension -in '.pyc', '.pyo') { continue }
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "Unexpected linked item $($item.FullName)"
        }
        $out = Join-Path $Target $item.Name
        if ($item.PSIsContainer) {
            Copy-RuntimeTree $item.FullName $out $Skip
        } else {
            [IO.File]::Copy($item.FullName, $out, $false)
        }
    }
}

if ($PrepareRuntime -or $RuntimeOnly) {
    if (Test-Path -LiteralPath $runtime) { throw 'Package a new runtime in a fresh output folder.' }
    if (-not $PythonRoot) { throw 'Set -PythonRoot to the .runtime directory from a verified portable release.' }
    $PythonRoot = (Resolve-Path -LiteralPath $PythonRoot).Path
    $site = Join-Path $PythonRoot 'Lib\site-packages'
    $outSite = Join-Path $runtime 'Lib\site-packages'
    $files = @('python.exe', 'python3.dll', 'python312.dll', 'vcruntime140.dll', 'vcruntime140_1.dll', 'LICENSE.txt')
    foreach ($name in $files) {
        if (-not (Test-Path -LiteralPath (Join-Path $PythonRoot $name))) { throw "Missing $name" }
    }
    foreach ($pkg in 'numpy', 'numpy.libs', 'PIL', 'numpy-2.3.5.dist-info\LICENSE.txt', 'pillow-13.0.0.dist-info\licenses\LICENSE') {
        if (-not (Test-Path -LiteralPath (Join-Path $site $pkg))) { throw "Missing $pkg" }
    }
    [void][IO.Directory]::CreateDirectory($runtime)
    foreach ($name in $files) { Copy-Item -LiteralPath (Join-Path $PythonRoot $name) -Destination $runtime }
    $dlls = [IO.Directory]::CreateDirectory((Join-Path $runtime 'DLLs'))
    foreach ($file in Get-ChildItem -LiteralPath (Join-Path $PythonRoot 'DLLs') -File) {
        if ($file.Name -notmatch '^(?:_test|_ctypes_test|_tkinter|_msi|tk86|tcl86)') {
            Copy-Item -LiteralPath $file.FullName -Destination $dlls.FullName
        }
    }
    $skip = @('__pycache__', 'site-packages', 'test', 'tests', 'tkinter', 'turtledemo', 'idlelib', 'ensurepip', 'venv', 'lib2to3')
    Copy-RuntimeTree (Join-Path $PythonRoot 'Lib') (Join-Path $runtime 'Lib') $skip
    foreach ($pkg in 'numpy', 'numpy.libs', 'PIL') {
        Copy-RuntimeTree (Join-Path $site $pkg) (Join-Path $outSite $pkg) $skip
    }
    foreach ($file in 'numpy-2.3.5.dist-info\LICENSE.txt', 'pillow-13.0.0.dist-info\licenses\LICENSE',
            'numpy-2.3.5.dist-info\METADATA', 'pillow-13.0.0.dist-info\METADATA') {
        $target = Join-Path $outSite $file
        [void][IO.Directory]::CreateDirectory((Split-Path -Parent $target))
        Copy-Item -LiteralPath (Join-Path $site $file) -Destination $target
    }
    # Resolve every import relative to this distribution, without site hooks or registry lookups.
    [IO.File]::WriteAllLines((Join-Path $runtime 'python312._pth'),
        [string[]]@('.', 'DLLs', 'Lib', 'Lib\site-packages', '..'), [Text.Encoding]::ASCII)
    $notice = @'
Local portable distribution for CSP Brush Manager (Windows x64).
Python 3.12.14 is packaged as a subset without the development toolchain,
test suites, package installers, or the Tk GUI. See LICENSE.txt.
For NumPy 2.3.5 and its bundled runtime licenses see
Lib\site-packages\numpy-2.3.5.dist-info\LICENSE.txt.
For Pillow 13.0.0 and its bundled runtime licenses see
Lib\site-packages\pillow-13.0.0.dist-info\licenses\LICENSE.
'@
    [IO.File]::WriteAllText((Join-Path $runtime 'NOTICE.txt'), $notice.Replace("`r`n", "`n"), [Text.Encoding]::ASCII)
}
if (Test-Path -LiteralPath (Join-Path $runtime 'python.exe')) {
    & (Join-Path $runtime 'python.exe') -E -B -s -X utf8 -c 'import sys, sqlite3, io, numpy, http.server, ctypes, ssl; from PIL import Image; c=sqlite3.connect(":memory:"); c.execute("create table check_db(k)"); c.deserialize(c.serialize()); buf=io.BytesIO(); Image.fromarray(numpy.zeros((3,3), dtype="uint8")).save(buf, format="PNG"); print(sys.version, sqlite3.sqlite_version, numpy.__version__, Image.__version__, Image.open(buf).size, sys.path)'
    if ($LASTEXITCODE -ne 0) { throw 'Portable dependency test failed.' }
}
if ($RuntimeOnly) { return }
$version = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'VERSION')).Trim()
if ($version -notmatch '^(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})$') {
    throw 'VERSION must contain a three-part release version.'
}
$framework = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$exe = Join-Path $PSScriptRoot 'CSPBrushManager.exe'
$stage = [IO.Directory]::CreateDirectory((Join-Path $PSScriptRoot ('.launcher-' + [guid]::NewGuid().ToString('N')))).FullName
$versionSource = Join-Path $stage 'Version.cs'
$candidate = Join-Path $stage 'CSPBrushManager.exe'
try {
    [IO.File]::WriteAllText($versionSource, ('[assembly: System.Reflection.AssemblyVersion("' + $version + '.0")]'), [Text.Encoding]::ASCII)
    $options = @('/nologo', '/target:winexe', '/platform:x64', '/optimize+', '/codepage:65001',
        "/out:$candidate", (Join-Path $PSScriptRoot 'Launcher.cs'), $versionSource)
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
        $references = foreach ($name in 'mscorlib', 'System', 'System.Core', 'System.Drawing', 'System.Windows.Forms') {
            "/reference:$framework\$name.dll"
        }
        & $dotnet.Source $roslyn /noconfig /nostdlib+ /deterministic+ "/pathmap:$stage=/_/obj,$PSScriptRoot=/_/src" @references @options
    } else {
        & (Join-Path $framework 'csc.exe') /reference:System.Windows.Forms.dll @options
    }
    if ($LASTEXITCODE -ne 0) { throw 'Launcher build failed.' }
    if ([Reflection.AssemblyName]::GetAssemblyName($candidate).Version.ToString() -ne "$version.0") {
        throw 'Launcher assembly version mismatch.'
    }
    if (Test-Path -LiteralPath $exe) {
        if ((Get-Item -LiteralPath $exe -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw 'Refusing to replace a linked launcher.'
        }
        [IO.File]::Replace($candidate, $exe, [NullString]::Value)
    } else {
        [IO.File]::Move($candidate, $exe)
    }
    Get-Item -LiteralPath $exe | Select-Object FullName, Length, @{Name='Version'; Expression={$_.VersionInfo.FileVersion}}
} finally {
    [IO.File]::Delete($versionSource)
    [IO.File]::Delete($candidate)
    [IO.Directory]::Delete($stage)
}
