# 자비스 자동 실행 켜기: 설치 확인 → 기존 자비스 종료 → 시작프로그램 바로가기 → 지금 백그라운드 실행
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
Write-Host '=== 자비스 자동 실행 켜기 ==='
$venvPy  = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$venvPyw = Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
$jarvisArgs = 'hey_jarvis.py --device-name Hands-Free --quiet'
try {
    if (-not (Test-Path -LiteralPath $venvPy)) {
        Write-Host '처음이라 설치부터 합니다. 몇 분 걸립니다...'
        $py = Get-Command py -ErrorAction SilentlyContinue
        if (-not $py) { $py = Get-Command python -ErrorAction SilentlyContinue }
        if (-not $py) { throw '파이썬이 없습니다. https://www.python.org/downloads/ 에서 설치하세요 ("Add python.exe to PATH" 체크).' }
        & $py.Source -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw '가상환경 만들기 실패' }
    }
    Write-Host '필요한 프로그램 확인 중...'
    & $venvPy -m pip install -q --disable-pip-version-check -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw '설치 실패 (위 메시지를 복사해서 보내 주세요)' }
    if (-not (Test-Path -LiteralPath $venvPyw)) { throw "pythonw.exe 가 없습니다: $venvPyw" }

    # Claude 설치·로그인 확인 + 음성 인식 모델 내려받기 (로그인 창이 뜨면 브라우저에서 로그인)
    Write-Host ''
    Write-Host '=== 질문 기능 준비 (Claude 설치/로그인, 음성 인식 모델) ==='
    & $venvPy hey_jarvis.py --setup
    if ($LASTEXITCODE -ne 0) { throw '질문 기능 준비 실패 (위 메시지를 복사해서 보내 주세요)' }

    # 이미 켜져 있는 자비스는 끄고 새로 켠다 (두 번 대답 방지)
    Get-CimInstance Win32_Process |
        Where-Object { $_.Name -like 'python*.exe' -and $_.CommandLine -like '*hey_jarvis.py*' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

    # 컴퓨터를 켤 때 창 없이 실행되도록 '시작프로그램'에 바로가기 만들기
    $lnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'HeyJarvis.lnk'
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
    $s.TargetPath = $venvPyw
    $s.Arguments = $jarvisArgs
    $s.WorkingDirectory = $PSScriptRoot
    $s.Save()

    # 지금 바로 백그라운드로 켜기
    Start-Process -FilePath $venvPyw -ArgumentList $jarvisArgs -WorkingDirectory $PSScriptRoot
    Write-Host ''
    Write-Host '완료! 지금부터 창 없이 항상 듣고 있습니다. 컴퓨터를 켤 때도 자동으로 켜집니다.' -ForegroundColor Green
    Write-Host '"Hey Jarvis" → "Yes, sir" 다음에 한국어로 질문하면, 화면 오른쪽 아래에 짧은 답이 뜹니다.'
    Write-Host '(처음 켜질 때 10~20초 걸릴 수 있습니다)'
    Write-Host '끄고 싶으면 autostart_off_windows.bat 을 더블클릭하세요.'
    Write-Host "기록(문제 생겼을 때 확인용): $(Join-Path $PSScriptRoot 'jarvis.log')"
} catch {
    Write-Host ''
    Write-Host "[!] $($_.Exception.Message)" -ForegroundColor Red
}
Read-Host 'Enter를 누르면 닫힙니다'
