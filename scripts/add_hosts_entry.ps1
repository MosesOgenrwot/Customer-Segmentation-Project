# Makes http://troyreece resolve on Windows. Run PowerShell as Administrator:
#   .\scripts\add_hosts_entry.ps1
param([string]$Ip = "127.0.0.1", [string]$Name = "troyreece")
$hosts = "$env:SystemRoot\System32\drivers\etc\hosts"
if (Select-String -Path $hosts -Pattern "\s$Name$" -Quiet) { Write-Host "$Name is already in the hosts file" }
else { Add-Content -Path $hosts -Value "$Ip $Name"; Write-Host "Added: $Ip $Name" }
