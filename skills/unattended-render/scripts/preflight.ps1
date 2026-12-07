# Is this Windows machine fit to run a job for hours or days without anyone at it?
# Reads settings and reports; it changes nothing.
#
#   powershell -ExecutionPolicy Bypass -File preflight.ps1 [-OutDir D:\renders] [-NeedGB 4] [-NeedDiskGB 50]
#
# -OutDir      where the job writes; its drive's free space is reported
# -NeedGB      free memory the job needs to start safely (default 4)
# -NeedDiskGB  free disk space the job needs (default 20)
#
# Each line starts with OK, WARN or INFO. WARN lines are things to tell the
# machine's owner before starting; the last line counts them.
param(
    [string]$OutDir = ".",
    [double]$NeedGB = 4,
    [double]$NeedDiskGB = 20
)
$ErrorActionPreference = "Continue"
$script:warns = 0
function Say-Line([string]$level, [string]$text) {
    if ($level -eq "WARN") { $script:warns++ }
    Write-Output ("{0,-5} {1}" -f $level, $text)
}
function Get-PowerSetting([string]$sub, [string]$setting) {
    # (AC value, DC value) of one setting of the active power plan, or $null
    # /qh, not /query: the lid setting is hidden on many laptops and /query does not show it
    $out = powercfg /qh SCHEME_CURRENT $sub $setting 2>$null
    if (-not $out) { return $null }
    $ac = ($out | Select-String "Current AC Power Setting Index:\s+0x([0-9a-fA-F]+)").Matches
    $dc = ($out | Select-String "Current DC Power Setting Index:\s+0x([0-9a-fA-F]+)").Matches
    if (-not $ac -or -not $dc) { return $null }
    return @([Convert]::ToInt32($ac[0].Groups[1].Value, 16), [Convert]::ToInt32($dc[0].Groups[1].Value, 16))
}
function Format-Idle([int]$seconds) {
    if ($seconds -eq 0) { return "never" }
    return ("after {0:n0} min" -f ($seconds / 60))
}

# --- power ---
$battery = Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $battery) {
    Say-Line "OK" "No battery: a desktop on mains power"
} elseif ($battery.BatteryStatus -eq 2 -or $battery.BatteryStatus -ge 6) {
    Say-Line "OK" ("On mains power (battery at {0}%)" -f $battery.EstimatedChargeRemaining)
} else {
    Say-Line "WARN" ("Running on battery ({0}%). Plug it in before a long job" -f $battery.EstimatedChargeRemaining)
}

$sleep = Get-PowerSetting "SUB_SLEEP" "STANDBYIDLE"
if ($sleep) {
    if ($sleep[0] -eq 0) { Say-Line "OK" "Sleep on mains power: never" }
    else { Say-Line "WARN" ("The machine sleeps {0} on mains power, even while a job runs in the background. Ask the owner before changing it" -f (Format-Idle $sleep[0])) }
    Say-Line "INFO" ("Sleep on battery: {0}" -f (Format-Idle $sleep[1]))
} else { Say-Line "INFO" "Could not read the sleep timeout" }

$hib = Get-PowerSetting "SUB_SLEEP" "HIBERNATEIDLE"
if ($hib -and $hib[0] -ne 0) { Say-Line "WARN" ("The machine hibernates {0} on mains power" -f (Format-Idle $hib[0])) }
elseif ($hib) { Say-Line "OK" "Hibernate on mains power: never" }

$lid = Get-PowerSetting "SUB_BUTTONS" "LIDACTION"
if ($lid) {
    $names = @("do nothing", "sleep", "hibernate", "shut down")
    $name = $names[[Math]::Min($lid[0], 3)]
    if ($lid[0] -eq 0) { Say-Line "OK" "Closing the lid on mains power: does nothing" }
    else { Say-Line "WARN" ("Closing the lid on mains power makes the machine {0}. Tell the owner to keep the lid open (a closed lid cost seven hours on one job)" -f $name) }
} else { Say-Line "INFO" "No lid setting (not a laptop, or it could not be read)" }

# --- restarts ---
$pending = @()
if (Test-Path "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired") { $pending += "Windows Update" }
if (Test-Path "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending") { $pending += "component servicing" }
if ($pending.Count) { Say-Line "WARN" ("A restart is already pending ({0}). Restart now, before the job, or Windows may do it mid-run" -f ($pending -join ", ")) }
else { Say-Line "OK" "No restart is pending" }

$ux = Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings" -ErrorAction SilentlyContinue
$paused = $false
if ($ux -and $ux.PauseUpdatesExpiryTime) {
    try {
        $until = [DateTime]::Parse($ux.PauseUpdatesExpiryTime).ToLocalTime()
        if ($until -gt (Get-Date)) { $paused = $true; Say-Line "OK" ("Windows Update is paused until {0:yyyy-MM-dd HH:mm}" -f $until) }
    } catch {}
}
if (-not $paused) {
    $hours = ""
    if ($ux -and $null -ne $ux.ActiveHoursStart) { $hours = " Active hours are {0}:00 to {1}:00; outside them it may restart by itself." -f $ux.ActiveHoursStart, $ux.ActiveHoursEnd }
    Say-Line "WARN" ("Windows Update is not paused, and an update can restart the machine during a job of more than a day.{0} Pausing it is the owner's choice" -f $hours)
}

# --- memory, GPU, disk ---
$os = Get-CimInstance Win32_OperatingSystem
$freeGB = [Math]::Round($os.FreePhysicalMemory / 1MB, 1)
$totalGB = [Math]::Round($os.TotalVisibleMemorySize / 1MB, 1)
if ($freeGB -ge $NeedGB) { Say-Line "OK" ("Memory: {0} GB free of {1} GB (the job needs {2})" -f $freeGB, $totalGB, $NeedGB) }
else { Say-Line "WARN" ("Memory: only {0} GB free of {1} GB; the job needs {2}. Close something first" -f $freeGB, $totalGB, $NeedGB) }

$smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if ($smi) {
    $gpu = & nvidia-smi --query-gpu=name,memory.used,memory.total,temperature.gpu --format=csv,noheader,nounits 2>$null | Select-Object -First 1
    if ($gpu) {
        $p = $gpu -split ",\s*"
        Say-Line "INFO" ("GPU: {0}, {1} of {2} MiB in use, {3} C" -f $p[0], $p[1], $p[2], $p[3])
    }
} else { Say-Line "INFO" "No nvidia-smi found; GPU memory not checked" }

try {
    $full = (Resolve-Path $OutDir -ErrorAction Stop).Path
    $drive = Get-PSDrive -Name $full.Substring(0, 1) -ErrorAction Stop
    $diskGB = [Math]::Round($drive.Free / 1GB, 1)
    if ($diskGB -ge $NeedDiskGB) { Say-Line "OK" ("Disk {0}: {1} GB free (the job needs {2})" -f $drive.Name, $diskGB, $NeedDiskGB) }
    else { Say-Line "WARN" ("Disk {0}: only {1} GB free; the job needs {2}" -f $drive.Name, $diskGB, $NeedDiskGB) }
} catch { Say-Line "INFO" ("Could not read free space for {0}" -f $OutDir) }

# --- what else is running ---
$heavy = Get-Process | Where-Object { $_.WorkingSet64 -gt 1GB } | Sort-Object WorkingSet64 -Descending | Select-Object -First 6
foreach ($p in $heavy) { Say-Line "INFO" ("Using over 1 GB now: {0} (pid {1}), {2:n1} GB" -f $p.ProcessName, $p.Id, ($p.WorkingSet64 / 1GB)) }
$renderers = Get-Process | Where-Object { $_.ProcessName -match "^(blender|ffmpeg|houdini|maya|unreal|cinema 4d)" }
if ($renderers) { Say-Line "WARN" ("Already running: {0}. One heavy job at a time" -f (($renderers | ForEach-Object { "$($_.ProcessName) (pid $($_.Id))" }) -join ", ")) }
else { Say-Line "OK" "No renderer or encoder is running" }

Write-Output ""
Write-Output ("{0} warnings. Nothing was changed." -f $script:warns)
