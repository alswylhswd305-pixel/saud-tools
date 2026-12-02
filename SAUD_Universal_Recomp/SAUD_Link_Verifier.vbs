' SAUD Code Alignment & Link Verifier - double-click to open the window (no console).
' Runs: pythonw -m saud.link_verifier --gui from this folder.
Set sh = CreateObject("WScript.Shell")
Set fs = CreateObject("Scripting.FileSystemObject")
here = fs.GetParentFolderName(WScript.ScriptFullName)
py = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Programs\Python\Python312\pythonw.exe"
If Not fs.FileExists(py) Then py = "pythonw.exe"
sh.CurrentDirectory = here
sh.Environment("PROCESS")("PYTHONDONTWRITEBYTECODE") = "1"
sh.Run """" & py & """ -m saud.link_verifier --gui", 1, False
