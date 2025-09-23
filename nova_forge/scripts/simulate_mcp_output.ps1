param([string]$Connector = "codex")

Write-Host "Simulating MCP output for $Connector"
Write-Output "Content-Length: 36`r`n`r`n{""jsonrpc"":""2.0"",""result"":{""ready"":true}}"
Write-Output "Content-Length: 120`r`n`r`n{""jsonrpc"":""2.0"",""result"":{""summary"":""Simulated execution"",""artifacts"":[{""name"":""sim.txt"",""type"":""text"",""content"":""demo""}]}}"
