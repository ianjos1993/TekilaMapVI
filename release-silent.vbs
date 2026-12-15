' Tekila Map: gera o pacote para compartilhar sem abrir janela. Resultado em release-log.txt e na pasta dist.
Set fso = CreateObject("Scripting.FileSystemObject")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
Set shell = CreateObject("WScript.Shell")
shell.CurrentDirectory = folder
shell.Run "cmd /c """ & folder & "\make-release.bat"" silent", 0, False
