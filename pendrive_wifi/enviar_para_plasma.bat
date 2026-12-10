@echo off
REM Copie um atalho deste arquivo para a pasta "Enviar para" do Windows:
REM   Win+R -> shell:sendto -> cole o atalho e renomeie para "Plasma".
REM Depois: botao direito no arquivo do CAMduct -> Enviar para -> Plasma.
set PLASMA_URL=http://plasma.local
python "%~dp0enviar.py" %*
pause
