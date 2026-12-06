# Run the project Python tools from a regular Windows PowerShell session.
# With no arguments, run the machine inventory. Other arguments go to Python.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$pythonArgs = $args
if (!$pythonArgs.Count) { $pythonArgs = @('tools/doctor.py', '--json') }

$python = Get-Command python.exe -All -CommandType Application -ErrorAction SilentlyContinue |
    Where-Object { $_.Source -notlike "$env:LOCALAPPDATA\Microsoft\WindowsApps\*" } |
    Select-Object -First 1 -ExpandProperty Source
if (!$python) {
    $engines = @($env:UE_ROOT)
    $manifest = "$env:ProgramData\Epic\UnrealEngineLauncher\LauncherInstalled.dat"
    if (Test-Path -LiteralPath $manifest) {
        $engines += (Get-Content -Raw -LiteralPath $manifest | ConvertFrom-Json).InstallationList |
            Where-Object { $_.AppName -like 'UE_*' } | Select-Object -ExpandProperty InstallLocation
    }
    $python = $engines | Where-Object { $_ } |
        ForEach-Object { Join-Path $_ 'Engine\Binaries\ThirdParty\Python3\Win64\python.exe' } |
        Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
}
if (!$python) { throw 'Supply Python 3 on PATH or set UE_ROOT to an engine with bundled Python.' }

# Set the compiler environment for this invocation and restore the caller afterwards.
$previous = @{}
function Set-ToolVariable($name, $value) {
    if (!$previous.ContainsKey($name)) {
        $previous[$name] = [Environment]::GetEnvironmentVariable($name)
    }
    [Environment]::SetEnvironmentVariable($name, $value)
}

Push-Location -LiteralPath $root
try {
    $git = Get-Command git.exe -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty Source
    $vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
    if (Test-Path -LiteralPath $vswhere) {
        $vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
        if ($vs) {
            $devCmd = Join-Path $vs 'Common7\Tools\VsDevCmd.bat'
            $devEnv = & $env:ComSpec /d /c "call `"$devCmd`" -no_logo -arch=x64 -host_arch=x64 >nul && set"
            if ($LASTEXITCODE) { throw 'Visual Studio could not initialize its x64 toolchain.' }
            foreach ($line in $devEnv) {
                if ($line -match '^(PATH|INCLUDE|LIB|LIBPATH|WindowsSdkDir|WindowsSDKVersion|VCToolsInstallDir)=(.*)$') {
                    Set-ToolVariable $Matches[1] $Matches[2]
                }
            }
        }
    }
    if (!$git -and (Get-Command Get-AppxPackage -ErrorAction SilentlyContinue)) {
        $git = Get-AppxPackage -Name 'OpenAI.CodexPrimaryRuntime*' | Sort-Object Version -Descending |
            ForEach-Object { Join-Path $_.InstallLocation 'dependencies\native\git\cmd\git.exe' } |
            Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    }
    if ($git) { Set-ToolVariable PATH "$(Split-Path -Parent $git);$env:PATH" }
    Set-ToolVariable PATH "$(Split-Path -Parent $python);$env:PATH"
    & $python @pythonArgs
    $result = $LASTEXITCODE
} finally {
    foreach ($name in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($name, $previous[$name])
    }
    Pop-Location
}
exit $result
