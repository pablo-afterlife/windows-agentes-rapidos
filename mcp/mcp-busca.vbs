' Sobe os servidores sem abrir janela. Crie um atalho deste arquivo em shell:startup.
pasta = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
CreateObject("WScript.Shell").Run "powershell -NoProfile -ExecutionPolicy Bypass -File """ & pasta & "\mcp-busca.ps1""", 0, False
