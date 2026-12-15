' Tekila Map: roda o build-and-install.bat sem abrir janela. O resultado fica em build-log.txt.
Set fso = CreateObject("Scripting.FileSystemObject")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
Set shell = CreateObject("WScript.Shell")
shell.CurrentDirectory = folder
shell.Run "cmd /c """ & folder & "\build-and-install.bat"" silent", 0, False
