' Strikeforce launcher: runs PLAY_Strikeforce.bat with no console window.
' Logs: play_logs\last_stdout.log / last_stderr.log next to this file.
Set sh = CreateObject("WScript.Shell")
Set fs = CreateObject("Scripting.FileSystemObject")
here = fs.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = here
sh.Run "cmd /c """ & here & "\PLAY_Strikeforce.bat""", 0, False
