; ═══════════════════════════════════════════════════════════════
; Inno Setup Script for "Tìm Số Điện Thoại" (Phone Crawler)
; Creates a professional Windows installer (.exe)
; ═══════════════════════════════════════════════════════════════

#define MyAppName "Tìm Số Điện Thoại"
#define MyAppNameEn "TimSoDienThoai"
#ifdef APP_VERSION
  ; APP_VERSION truyền từ CLI (vd: 1.1.6 — workflow đã strip 'v').
  #define MyAppVersion APP_VERSION
#else
  #define MyAppVersion "0.0.0"
#endif
#define MyAppPublisher "BinhBiTec"
#define MyAppURL "https://github.com/binhbitec/timso_v1.01"
#define MyAppExeName "TimSoDienThoai.exe"

[Setup]
; Application info
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}

; Install directory
DefaultDirName={autopf}\{#MyAppNameEn}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes

; Output
OutputDir=..\dist
#ifdef APP_VERSION
OutputBaseFilename=Setup_TimSoDienThoai_Windows_v{#APP_VERSION}
#else
OutputBaseFilename=Setup_TimSoDienThoai_Windows
#endif
SetupIconFile=..\assets\app_icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}

; Compression
Compression=lzma2/ultra64
SolidCompression=yes
LZMAUseSeparateProcess=yes

; Visual
WizardStyle=modern
WizardSizePercent=110

; Privileges (install for current user by default, no admin required)
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog



; Misc
AllowNoIcons=yes
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "vietnamese"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Tạo biểu tượng trên màn hình Desktop"; GroupDescription: "Biểu tượng bổ sung:"
Name: "startmenuicon"; Description: "Tạo biểu tượng trong Start Menu"; GroupDescription: "Biểu tượng bổ sung:"

[Files]
; Main executable
Source: "..\dist\{#MyAppNameEn}\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

; All bundled files (PyInstaller output)
Source: "..\dist\{#MyAppNameEn}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs



[Icons]
; Start Menu shortcut
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: startmenuicon
Name: "{group}\Gỡ cài đặt {#MyAppName}"; Filename: "{uninstallexe}"; Tasks: startmenuicon

; Desktop shortcut
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; Auto-launch app sau khi cài (cả silent mode — phục vụ flow auto-update).
Filename: "{app}\{#MyAppExeName}"; Description: "Chạy {#MyAppName} ngay bây giờ"; Flags: nowait postinstall

[UninstallDelete]
; Clean up generated app data files on uninstall
Type: filesandordirs; Name: "{userappdata}\TimSoDienThoai"
Type: filesandordirs; Name: "{app}\__pycache__"
