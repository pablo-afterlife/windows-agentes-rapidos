# Prioridade "acima do normal" para os programas dos agentes, aplicada pelo Windows quando o processo nasce.
# Ligar:    powershell -ExecutionPolicy Bypass -File prioridade-agentes.ps1
# Desfazer: powershell -ExecutionPolicy Bypass -File prioridade-agentes.ps1 -Desfazer
param([switch]$Desfazer)
$ErrorActionPreference = 'Stop'
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) {
    $a = "-NoProfile -NoExit -ExecutionPolicy Bypass -File `"$PSCommandPath`""
    if ($Desfazer) { $a += ' -Desfazer' }
    Start-Process powershell.exe -Verb RunAs -ArgumentList $a
    return
}
$base = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options'
foreach ($n in 'claude', 'node', 'git', 'bash', 'powershell', 'python', 'uv', 'gh', 'rg') {
    $k = "$base\$n.exe"
    $p = "$k\PerfOptions"
    if ($Desfazer) {
        if (Test-Path $p) { Remove-ItemProperty $p -Name CpuPriorityClass -ErrorAction SilentlyContinue }
        # so apaga chave que ficou vazia
        foreach ($c in $p, $k) {
            if (Test-Path $c) { $i = Get-Item $c; if ($i.ValueCount -eq 0 -and $i.SubKeyCount -eq 0) { Remove-Item $c } }
        }
        "$n.exe: regra removida"
    } else {
        if (-not (Test-Path $k)) { New-Item $k | Out-Null }
        if (-not (Test-Path $p)) { New-Item $p | Out-Null }
        New-ItemProperty $p -Name CpuPriorityClass -PropertyType DWord -Value 6 -Force | Out-Null
        "$n.exe: acima do normal (6 = $((Get-ItemProperty $p).CpuPriorityClass))"
    }
}
'Pronto. Vale para processos novos; os que ja estao abertos continuam como estavam.'
