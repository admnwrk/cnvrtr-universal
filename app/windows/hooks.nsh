; Silent-Installation mit Lizenz:
;   Cnvrtr-Universal-Windows-x64-Setup.exe /S /ALLUSERS /EMAIL=kaeufer@example.com /CODE=CNV1.xxx.yyy
; Die App prüft Code und Mail selbst und schreibt die rechnerweite Lizenz nach %ProgramData%\Cnvrtr\license.
!include "FileFunc.nsh"

!macro NSIS_HOOK_POSTINSTALL
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/EMAIL=" $R1
  ${GetOptions} $R0 "/CODE=" $R2
  ${If} $R1 != ""
  ${OrIf} $R2 != ""
    nsExec::ExecToLog '"$INSTDIR\${MAINBINARYNAME}.exe" --install-license --email "$R1" --code "$R2"'
    Pop $R3
    ${If} $R3 != "0"
      SetErrorLevel 10
      IfSilent +2
        MessageBox MB_ICONEXCLAMATION "Die Lizenz konnte nicht installiert werden (Fehler $R3). Bitte E-Mail-Adresse und Lizenzcode prüfen."
    ${EndIf}
  ${EndIf}
!macroend
