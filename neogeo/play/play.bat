@echo off
rem Plays Legend of the Fireblade in MAME (Windows): from the folder mame.exe is in
cd /d "%~dp0"
mame.exe neogeo fireblade -rompath roms -hashpath hash -ctrlrpath ctrlr -ctrlr fireblade -nvram_directory saves -cfg_directory saves
if errorlevel 1 pause
