# 자비스 끄기 + 자동 실행 해제
Write-Host '=== 자비스 끄기 + 자동 실행 해제 ==='
Get-CimInstance Win32_Process |
    Where-Object { $_.Name -like 'python*.exe' -and $_.CommandLine -like '*hey_jarvis.py*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
$lnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'HeyJarvis.lnk'
Remove-Item -LiteralPath $lnk -ErrorAction SilentlyContinue
Write-Host '꺼졌습니다. 다시 켜려면 autostart_on_windows.bat 을 더블클릭하세요.' -ForegroundColor Green
Read-Host 'Enter를 누르면 닫힙니다'
