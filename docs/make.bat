@ECHO OFF
REM Build the documentation on Windows: make.bat html
if "%SPHINXBUILD%" == "" set SPHINXBUILD=sphinx-build
%SPHINXBUILD% -M %1 . _build
