[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $Stage,
    [switch] $SandboxTest
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
. (Join-Path $root 'tools\windows-build.ps1')
$stage = (Get-Item -LiteralPath $Stage -Force).FullName
$allowed = if ($SandboxTest) { Join-Path $root '.qa' } else { Join-Path $root 'dist' }
if (!$stage.StartsWith($allowed + '\', [StringComparison]::OrdinalIgnoreCase) -or
    ((Get-Item -LiteralPath $stage -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'Use a private build directory under dist (or .qa for isolated builds).'
}
$version = [IO.File]::ReadAllText((Join-Path $root 'VERSION')).Trim()
if ($version -notmatch '^\d{1,5}\.\d{1,5}\.\d{1,5}$') { throw 'Invalid application version.' }
$zip = Join-Path $stage "CSPBrushManager-$version-portable.zip"
$setup = Join-Path $stage "CSPBrushManager-$version-setup-win-x64.exe"
$uninstaller = Join-Path $stage 'Uninstall.exe'
$inventory = Join-Path $stage 'inventory.txt'
$hashFile = Join-Path $stage 'uninstaller.sha256'
$versionSource = Join-Path $stage 'Version.cs'
[IO.File]::WriteAllText($versionSource, ('[assembly: System.Reflection.AssemblyVersion("' + $version + '.0")]'), [Text.Encoding]::ASCII)
New-ManagerIcon -Stage $stage

$source = foreach ($file in 'Distribution.cs', 'InstallEngine.cs', 'Payload.cs', 'Integration.cs', 'Shortcut.cs', 'Program.cs', 'SetupWindow.cs') {
    Join-Path $PSScriptRoot $file
}
$source += $versionSource
$flags = @(("/win32icon:" + (Join-Path $stage 'Manager.ico')), "/resource:$inventory,inventory")
if ($SandboxTest) {
    $source += Join-Path $root 'tests\SandboxShell.cs'
    $flags += '/define:INSTALLER_TEST'
} else {
    $source += Join-Path $PSScriptRoot 'WindowsShell.cs'
}
New-ManagerExecutable -Stage $stage -Output $uninstaller -Source $source -Extra ($flags + '/define:UNINSTALL')
$sha = [Security.Cryptography.SHA256]::Create()
try {
    $bytes = $sha.ComputeHash([IO.File]::ReadAllBytes($uninstaller))
    $hash = [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
    [IO.File]::WriteAllText($hashFile, $hash, [Text.Encoding]::ASCII)
} finally { $sha.Dispose() }
$flags += @("/resource:$uninstaller,uninstaller", "/resource:$hashFile,uninstaller-hash", "/resource:$zip,portable")
New-ManagerExecutable -Stage $stage -Output $setup -Source $source -Extra $flags
foreach ($binary in $uninstaller, $setup) {
    if ([Reflection.AssemblyName]::GetAssemblyName($binary).Version.ToString() -ne "$version.0") {
        throw "Version mismatch in $binary"
    }
}
