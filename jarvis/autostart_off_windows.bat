@echo off
chcp 65001 >nul
echo === 자비스 끄기 + 자동 실행 해제 ===
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*.exe' -and $_.CommandLine -like '*hey_jarvis.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
powershell -NoProfile -Command "Remove-Item -ErrorAction SilentlyContinue ([Environment]::GetFolderPath('Startup')+'\HeyJarvis.lnk')"
echo 꺼졌습니다. 다시 켜려면 autostart_on_windows.bat 을 더블클릭하세요.
pause
