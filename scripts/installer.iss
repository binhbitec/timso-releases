[Setup]
AppName=Tìm Số Điện Thoại
AppVersion=1.0
DefaultDirName={autopf}\TimSoDienThoai
DefaultGroupName=Tìm Số Điện Thoại
UninstallDisplayIcon={app}\TimSoDienThoai.exe
Compression=lzma2
SolidCompression=yes
OutputDir=..\dist
OutputBaseFilename=Setup_TimSoDienThoai_Windows
SetupIconFile=..\assets\app_icon.ico

[Files]
Source: "..\dist\TimSoDienThoai\TimSoDienThoai.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\TimSoDienThoai\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Tìm Số Điện Thoại"; Filename: "{app}\TimSoDienThoai.exe"
Name: "{autodesktop}\Tìm Số Điện Thoại"; Filename: "{app}\TimSoDienThoai.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Tạo biểu tượng trên màn hình (Desktop Icon)"; GroupDescription: "Additional icons:"; Flags: unchecked
