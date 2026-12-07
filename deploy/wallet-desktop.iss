#ifndef AppVersion
  #error Provide the desktop wallet version
#endif
#ifndef Stage
  #error Provide the exact staged wallet directory
#endif
#ifndef Output
  #error Provide the installer output directory
#endif
#ifndef Filename
  #error Provide the installer filename
#endif
[Setup]
AppId={{51651F9D-6639-4D7B-AF79-4A96743C8B5B}
AppName=SOVEREIGN Wallet
AppPublisher=MONTREAL.AI
AppPublisherURL=https://montrealai.github.io/CRYPTOGENESIS/
AppVersion={#AppVersion}
DefaultDirName={localappdata}\SovereignWalletSoftware\Desktop
DefaultGroupName=SOVEREIGN Wallet
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0.19045
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
OutputDir={#Output}
OutputBaseFilename={#Filename}
SetupIconFile={#Stage}\sovereign-wallet.ico
UninstallDisplayIcon={app}\sovereign-wallet.ico
#ifdef WalletSigning
SignTool=wallet-sign
SignTool=wallet-audit
SignedUninstaller=yes
SignedUninstallerDir={#Output}
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Files]
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{userprograms}\SOVEREIGN Wallet"; Filename: "{app}\python\pythonw.exe"; Parameters: "-IB ""{app}\launch.py"" --launch"; WorkingDir: "{app}"; IconFilename: "{app}\sovereign-wallet.ico"

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: "-IB ""{app}\launch.py"" --launch"; WorkingDir: "{app}"; Flags: postinstall nowait skipifsilent
