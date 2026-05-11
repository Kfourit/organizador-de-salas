@echo off
echo ============================================================
echo  Organizador de Supervisao de Provas - Build do executavel
echo ============================================================
echo.

echo [1/2] Instalando PyInstaller (se necessario)...
pip install pyinstaller
if %errorlevel% neq 0 (
    echo ERRO: Falha ao instalar PyInstaller.
    pause
    exit /b 1
)

echo.
echo [2/2] Construindo o executavel...
pyinstaller --onefile --windowed --name "OrganizadorDeProvas" main.py
if %errorlevel% neq 0 (
    echo ERRO: Falha ao gerar o executavel.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  Concluido com sucesso!
echo  Executavel: dist\OrganizadorDeProvas.exe
echo  O banco de dados sera criado na mesma pasta do .exe
echo ============================================================
pause
