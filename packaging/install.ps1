# Memos를 이 사용자 계정에 설치하거나 지운다 (관리자 권한 필요 없음).
#   powershell -ExecutionPolicy Bypass -File packaging\install.ps1              dist\Memos 를 설치 (덮어 설치도 같음)
#   powershell -ExecutionPolicy Bypass -File packaging\install.ps1 -Uninstall
# 메모와 설정(~\.memoit_custom)은 설치할 때도 지울 때도 건드리지 않는다.
# 종료 코드: 0 성공, 2 Memos가 켜져 있어 못 함, 1 그 밖의 실패
param([string]$Source, [switch]$Uninstall, [switch]$Quiet)
$ErrorActionPreference = 'Stop'

$name = 'Memos'
$dir = Join-Path $env:LOCALAPPDATA "Programs\$name"
$exe = Join-Path $dir "$name.exe"
$items = "$name.exe", '_internal', 'install.ps1'      # 설치한 것. 이 폴더에 다른 파일이 있어도 지우지 않는다
$link = Join-Path ([Environment]::GetFolderPath('Programs')) "$name.lnk"
$uninstallKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$name"
$runKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$approvedKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run'
$runName = 'MemoitApp'                                # 앱의 환경설정이 쓰는 이름 (core/sync_manager.py)
$trayKey = 'HKCU:\Control Panel\NotifyIconSettings'    # Windows 설정 > 작업 표시줄 > 기타 시스템 트레이 아이콘
$shell = New-Object -ComObject WScript.Shell

function Test-Running {
    $mutex = $null                                    # 어디에 있는 Memos든 켜져 있으면 잡고 있는 이름 (main.py)
    if ([Threading.Mutex]::TryOpenExisting('Local\MemoitApp_SingleInstance', [ref]$mutex)) { $mutex.Dispose(); return $true }
    [bool](Get-Process -Name $name -ErrorAction SilentlyContinue | Where-Object Path -eq $exe)
}

# 강제로 끄지 않고, 쓰던 글을 저장하고 끝내 달라고 앱에 알린다 (4.0.0부터 알아듣는다).
function Stop-Memos {
    if (-not (Test-Running)) { return }
    try {
        $pipe = New-Object IO.Pipes.NamedPipeClientStream '.', 'MemoitApp_SingleInstance_IPC', 'InOut'
        $pipe.Connect(2000)
        $pipe.Write([Text.Encoding]::ASCII.GetBytes('quit'), 0, 4)
        $pipe.WaitForPipeDrain()
        $pipe.Dispose()
    } catch { }
    $until = (Get-Date).AddSeconds(12)
    while (Test-Running) {
        if ((Get-Date) -gt $until) {
            [Console]::Error.WriteLine('Memos가 켜져 있어요. 트레이 아이콘을 우클릭해 종료한 뒤 다시 하세요.')
            exit 2
        }
        Start-Sleep -Milliseconds 200
    }
}

# 막 꺼진 앱이나 백신이 파일을 잠깐 잡고 있을 수 있어 몇 번 다시 해 본다.
function Retry([scriptblock]$do) {
    for ($i = 1; ; $i++) {
        try { & $do; return } catch { if ($i -ge 15) { throw }; Start-Sleep -Milliseconds 300 }
    }
}

function Remove-Tree([string]$path) {
    if (Test-Path -LiteralPath $path) { Retry { Remove-Item -LiteralPath $path -Recurse -Force } }
}

# Windows는 트레이 아이콘을 띄웠던 exe를 위치마다 하나씩 기억해 두고, exe가 없어져도 목록에 남긴다.
function Get-TrayItem {
    Get-ChildItem $trayKey -ErrorAction SilentlyContinue | ForEach-Object {
        $path = (Get-ItemProperty -LiteralPath $_.PSPath -ErrorAction SilentlyContinue).ExecutablePath
        if ($path -match '\\Memos(_[^\\]*)?\.exe$') { [pscustomobject]@{ Key = $_.PSPath; Path = $path } }
    }
}

if ($Uninstall) {
    Set-Location $env:TEMP                            # 지울 폴더 안에서 실행됐어도 지울 수 있게
    Stop-Memos
    foreach ($item in $items + '.new', '.old') { Remove-Tree (Join-Path $dir $item) }
    if ((Test-Path -LiteralPath $dir) -and -not (Get-ChildItem -LiteralPath $dir -Force)) { Remove-Item -LiteralPath $dir }
    # 자동 실행은 설치본을 가리킬 때만 지운다 (따로 두고 쓰는 exe의 것은 남김)
    $run = (Get-ItemProperty $runKey -ErrorAction SilentlyContinue).$runName
    if ($run -and $run.Trim('"') -eq $exe) {
        foreach ($key in $runKey, $approvedKey) { Remove-ItemProperty -Path $key -Name $runName -ErrorAction SilentlyContinue }
    }
    Get-TrayItem | Where-Object Path -eq $exe | ForEach-Object { Remove-Item -LiteralPath $_.Key -Recurse }
    if (Test-Path -LiteralPath $link) { Remove-Item -LiteralPath $link }
    if (Test-Path $uninstallKey) { Remove-Item $uninstallKey }
    $said = "$name 을(를) 지웠어요. 메모와 설정($HOME\.memoit_custom)은 남겨 뒀어요."
    if ($Quiet) { Write-Host $said } else { $shell.Popup($said, 0, "$name 제거", 64) | Out-Null }
    return
}

if (-not $Source) { $Source = Join-Path (Split-Path $PSScriptRoot) "dist\$name" }
if (-not (Test-Path -LiteralPath "$Source\$name.exe")) { throw "먼저 packaging\build.py로 빌드하세요: $Source" }

# 새 파일을 옆에 다 풀어 둔 다음에 앱을 끄고 바꾼다. 바꾸다 실패하면 쓰던 것으로 되돌린다.
$new, $old = (Join-Path $dir '.new'), (Join-Path $dir '.old')
Remove-Tree $new
New-Item -ItemType Directory -Force $new | Out-Null
Copy-Item -Path "$Source\*" -Destination $new -Recurse
Copy-Item -LiteralPath $PSCommandPath -Destination "$new\install.ps1" -Force
Stop-Memos
Remove-Tree $old
New-Item -ItemType Directory -Force $old | Out-Null
try {
    foreach ($item in $items) {
        if (Test-Path -LiteralPath "$dir\$item") { Retry { Move-Item -LiteralPath "$dir\$item" -Destination "$old\$item" } }
        Retry { Move-Item -LiteralPath "$new\$item" -Destination "$dir\$item" }
    }
} catch {
    foreach ($item in $items) {
        if (Test-Path -LiteralPath "$old\$item") {
            Remove-Tree "$dir\$item"
            Move-Item -LiteralPath "$old\$item" -Destination "$dir\$item"
        }
    }
    throw
}
Remove-Tree $old
Remove-Tree $new

$s = $shell.CreateShortcut($link)
$s.TargetPath = $exe
$s.WorkingDirectory = $dir
$s.Description = '화면 위에 띄워 두고 쓰는 스티커 메모'
$s.Save()

# 자동 실행은 한 곳(Run의 MemoitApp)에만 둔다. 예전 exe로 켜 두었으면 설치본으로 옮기고, 꺼 두었으면 켜지 않는다.
# 시작프로그램 폴더에 손으로 넣은 Memos.exe 바로가기는 예전 exe를 먼저 띄우므로 이것으로 합친다.
$shortcuts = @(Get-ChildItem -LiteralPath ([Environment]::GetFolderPath('Startup')) -Filter *.lnk -ErrorAction SilentlyContinue |
    Where-Object { $target = $shell.CreateShortcut($_.FullName).TargetPath; $target -and (Split-Path $target -Leaf) -eq "$name.exe" })
$run = (Get-ItemProperty $runKey -ErrorAction SilentlyContinue).$runName
if ($run -or $shortcuts) {
    if (-not (Test-Path $runKey)) { New-Item $runKey -Force | Out-Null }
    Set-ItemProperty $runKey $runName "`"$exe`""
    $shortcuts | ForEach-Object { Remove-Item -LiteralPath $_.FullName }
}

# 예전 위치의 Memos가 남긴 트레이 항목을 지워, 목록에 설치본 하나만 보이게
Get-TrayItem | Where-Object Path -ne $exe | ForEach-Object { Remove-Item -LiteralPath $_.Key -Recurse }

# Windows 설정 > 앱 > 설치된 앱에 나오고 거기서 지울 수 있게
New-Item $uninstallKey -Force | Out-Null
$version = (Get-Item -LiteralPath $exe).VersionInfo.ProductVersion
$size = [int]((Get-ChildItem -LiteralPath $dir -Recurse -File | Measure-Object Length -Sum).Sum / 1KB)
$remove = "`"$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe`" -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$dir\install.ps1`" -Uninstall"
Set-ItemProperty $uninstallKey DisplayName $name
Set-ItemProperty $uninstallKey DisplayVersion $version
Set-ItemProperty $uninstallKey DisplayIcon $exe
Set-ItemProperty $uninstallKey Publisher 'ADER'
Set-ItemProperty $uninstallKey InstallLocation $dir
Set-ItemProperty $uninstallKey UninstallString $remove
Set-ItemProperty $uninstallKey QuietUninstallString "$remove -Quiet"
Set-ItemProperty $uninstallKey EstimatedSize $size -Type DWord
Set-ItemProperty $uninstallKey NoModify 1 -Type DWord
Set-ItemProperty $uninstallKey NoRepair 1 -Type DWord

Write-Host "$name $version 설치 끝: $dir"
