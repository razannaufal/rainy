' Windowless launcher for Rainy — double-click to start with zero console window.
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
baseDir = fso.GetParentFolderName(WScript.ScriptFullName)
pyw = baseDir & "\venv\Scripts\pythonw.exe"
entry = baseDir & "\rainy.pyw"

If Not fso.FileExists(pyw) Then
    pyw = "pythonw.exe"
End If

sh.CurrentDirectory = baseDir
sh.Run """" & pyw & """ """ & entry & """", 0, False
