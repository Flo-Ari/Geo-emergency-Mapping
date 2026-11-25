Unicode true
!include "MUI2.nsh"
!ifndef PAYLOAD
  !error "PAYLOAD is required"
!endif
!ifndef OUTPUT
  !error "OUTPUT is required"
!endif
Name "Geo-emergency Mapping"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\GeoEmergencyMapping\app"
RequestExecutionLevel user
SetCompressor /SOLID lzma
!define MUI_ABORTWARNING
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${PAYLOAD}\LICENSE"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"
!insertmacro MUI_LANGUAGE "English"
Section "Application"
  SetOutPath "$INSTDIR"
  File /r "${PAYLOAD}\*.*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\Geo-emergency Mapping"
  CreateShortcut "$SMPROGRAMS\Geo-emergency Mapping\Start.lnk" "$INSTDIR\deploy\windows\launch.cmd" "start"
  CreateShortcut "$SMPROGRAMS\Geo-emergency Mapping\Stop.lnk" "$INSTDIR\deploy\windows\launch.cmd" "stop"
  CreateShortcut "$SMPROGRAMS\Geo-emergency Mapping\Status.lnk" "$INSTDIR\deploy\windows\launch.cmd" "status"
  CreateShortcut "$SMPROGRAMS\Geo-emergency Mapping\Uninstall.lnk" "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\GeoEmergencyMapping" "DisplayName" "Geo-emergency Mapping"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\GeoEmergencyMapping" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd
Section "Uninstall"
  MessageBox MB_OK "Stop the platform before uninstalling. User configuration and Docker data volumes are preserved."
  RMDir /r "$SMPROGRAMS\Geo-emergency Mapping"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\GeoEmergencyMapping"
  ; Remove known installed product entries, never the sibling state directory.
  RMDir /r "$INSTDIR\backend"
  RMDir /r "$INSTDIR\frontend"
  RMDir /r "$INSTDIR\deploy"
  RMDir /r "$INSTDIR\data"
  Delete "$INSTDIR\docker-compose.yml"
  Delete "$INSTDIR\.env.example"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
