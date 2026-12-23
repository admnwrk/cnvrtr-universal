; Silent-Installation mit Lizenz (Deploy-Variante):
;   Cnvrtr-Universal-Deploy-Windows-x64-Setup.exe /S /ALLUSERS /EMAIL=kaeufer@example.com /CODE=CNV1.xxx.yyy
;   ... /EMAIL=kaeufer@example.com /CODEFILE=\\server\share\cnvrtr-code.txt   (Code nicht in der Kommandozeile)
; Die App prüft Code und Mail selbst und schreibt %ProgramData%\Cnvrtr\license.
; Die Werte gehen über Umgebungsvariablen an die App, nicht über eine Kommandozeile:
; so lassen sich keine weiteren Argumente einschleusen.

!macro NSIS_HOOK_POSTINSTALL
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/EMAIL=" $R1
  ${GetOptions} $R0 "/CODE=" $R2
  ${GetOptions} $R0 "/CODEFILE=" $R4
  ${If} $R1 != ""
  ${OrIf} $R2 != ""
  ${OrIf} $R4 != ""
    ${If} $R4 != ""
      ClearErrors
      FileOpen $R5 $R4 r
      ${IfNot} ${Errors}
        FileRead $R5 $R2 4096
        FileClose $R5
      ${EndIf}
    ${EndIf}
    System::Call 'kernel32::SetEnvironmentVariable(t "CNVRTR_LICENSE_EMAIL", t R1)'
    System::Call 'kernel32::SetEnvironmentVariable(t "CNVRTR_LICENSE_CODE", t R2)'
    nsExec::ExecToLog '"$INSTDIR\${MAINBINARYNAME}.exe" --install-license --from-env'
    Pop $R3
    System::Call 'kernel32::SetEnvironmentVariable(t "CNVRTR_LICENSE_EMAIL", p 0)'
    System::Call 'kernel32::SetEnvironmentVariable(t "CNVRTR_LICENSE_CODE", p 0)'
    StrCpy $R2 ""
    ${If} $R3 != "0"
      SetErrorLevel 10
      IfSilent +2
        MessageBox MB_ICONEXCLAMATION "Die Lizenz konnte nicht installiert werden (Fehler $R3). Bitte E-Mail-Adresse und Lizenzcode prüfen."
    ${EndIf}
  ${EndIf}
!macroend
