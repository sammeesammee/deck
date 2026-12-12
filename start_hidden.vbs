' Launch the Control Deck server silently without a visible console window
Set WshShell = CreateObject("WScript.Shell")
WshShell.Run chr(34) & Replace(WScript.ScriptFullName, "start_hidden.vbs", "start_deck.bat") & chr(34), 0
Set WshShell = Nothing