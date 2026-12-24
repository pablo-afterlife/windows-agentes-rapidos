# Servidores MCP de busca (searxng) e leitura (localweb): um de cada para todas as sessoes do Claude Code.
# Sobe o que nao estiver no ar. Chamar no logon (mcp-busca.vbs) e, se quiser, por uma tarefa agendada.
param([int]$PortaBusca = 8895, [int]$PortaLeitura = 8896)
$servidores = @(
    @{ Porta = $PortaBusca; Marca = "*mcp_searxng.py*--http $PortaBusca*"; Exe = 'uv.exe'; Args = "run --quiet --script `"$PSScriptRoot\mcp_searxng.py`" --http $PortaBusca" },
    # Laco Selector: o padrao do Windows fecha a escuta se um cliente aborta no accept (python/cpython#93821).
    @{ Porta = $PortaLeitura; Marca = "*localweb.server*port=$PortaLeitura*"; Exe = "$env:APPDATA\uv\tools\localweb\Scripts\python.exe"; Args = "-c `"import asyncio; asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy()); from localweb.server import build; build().run('streamable-http', host='127.0.0.1', port=$PortaLeitura, stateless_http=True)`"" }
)
foreach ($s in $servidores) {
    if (Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort $s.Porta -State Listen -ErrorAction SilentlyContinue) { continue }
    # vivo sem escutar a porta = travado: sai antes de subir outro
    Get-CimInstance Win32_Process -Filter "Name='python.exe' or Name='uv.exe'" | Where-Object { $_.CommandLine -like $s.Marca } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Process -FilePath $s.Exe -ArgumentList $s.Args -WindowStyle Hidden
    "porta $($s.Porta): iniciado"
}
