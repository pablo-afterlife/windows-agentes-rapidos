# windows-agentes-rapidos

Ajustes para o Claude Code e outros agentes esperarem menos no Windows: terminal, PowerShell, ganchos e servidores de busca.

## O problema

- O Windows prende nos núcleos econômicos o que nasce de uma janela coberta ou minimizada. Num i5 de 12 núcleos lógicos, tudo ficava em 4.
- Cada programa aberto custa de 100 a 200 ms (o antivírus examina cada um), e os agentes abrem vários por comando.

## Ganhos medidos

Medianas no mesmo PC, dezembro de 2026. Nas linhas com ¹, parte pode ser o processador mais livre no "depois".

| O que | Antes | Depois | Δ | Peça |
|---|---|---|---|---|
| Abrir o PowerShell ¹ | 720 ms | 265 ms | −63% | `prioridade/` |
| Ferramenta PowerShell do Claude ¹ | 1.962 ms | 639 ms | −67% | `prioridade/` e `orca/` |
| Ferramenta Bash do Claude ¹ | 683 ms | 223 ms | −67% | `prioridade/` e `orca/` |
| Ferramenta Read do Claude ¹ | 507 ms | 136 ms | −73% | `prioridade/` e `orca/` |
| Importar bibliotecas no Python | 2.008 ms | 976 ms | −51% | `prioridade/` |
| Gancho do Orca, por disparo | 80 ms | 29 ms | −64% | `orca/` |
| Barra de status, uso de um núcleo | 38 a 47% | 7 a 9% | cerca de −80% | `claude/` |
| Servidores de busca, processos (15 sessões) | 116 | 7 | −94% | `mcp/` |
| Servidores de busca, memória | 2.128 MB | 148 MB | −93% | `mcp/` |
| Busca na memória (Hindsight) | 6,6 s | 2,0 s | −70% | `hindsight/` |

## Peças

### `prioridade/`: programas dos agentes acima do normal

```
powershell -ExecutionPolicy Bypass -File prioridade\prioridade-agentes.ps1
```

Pede administrador e vale para programa aberto depois. Também tira os programas dos núcleos econômicos. Pode esquentar um pouco mais. Desfazer: o mesmo comando com `-Desfazer`.

### `orca/`: ganchos do Orca sem o `cmd.exe` na frente

Só para quem usa o Orca. Rode `node orca-hooks-diretos.js` num gancho `SessionStart` do Claude Code, porque o Orca regrava os ganchos dele. Desfazer: tire o gancho e reinicie o Orca.

### `claude/`: barra de status leve

Mostra quando o cache da conversa vence e o tamanho do contexto. Em `~/.claude/settings.json`:

```json
"statusLine": { "type": "command", "command": "node C:/caminho/claude/statusline-cache.js" }
```

### `mcp/`: um servidor de busca para todas as sessões

Precisa do [uv](https://docs.astral.sh/uv/), de um SearXNG em `127.0.0.1:8888` e do `localweb` instalado pelo `uv tool`. Crie um atalho de `mcp-busca.vbs` em `shell:startup` e registre:

```
claude mcp add --scope user --transport http searxng http://127.0.0.1:8895/mcp
claude mcp add --scope user --transport http localweb http://127.0.0.1:8896/mcp
```

Se um servidor cair, todas as sessões ficam sem ele até rodar `mcp-busca.ps1` de novo.

### `hindsight/`: reordenador no vídeo integrado

Serviço no protocolo TEI, em `127.0.0.1:8898`, que ordena os resultados do Hindsight com OpenVINO. Ocupa cerca de 750 MB de RAM. Instale o `requisitos.txt` num `.venv`, ponha `model.onnx` e `tokenizer.json` do `hindsight-ai/hs-rerank-1` em `hindsight/modelo/` e confira com `python servidor.py --teste`. No Hindsight:

```
HINDSIGHT_API_RERANKER_PROVIDER=tei
HINDSIGHT_API_RERANKER_TEI_URL=http://host.docker.internal:8898
```

### `medicao/`: antes e depois

```
set MEDIR_REPO=C:\caminho\de\um\repositorio
python medir-tudo.py antes windows
python medir-tudo.py depois windows
python medir-tudo.py comparar antes depois
```

Compare só com o processador em uso parecido; o medidor anota o uso no começo e no fim.

## Veja também

Para o Hermes Agent: `hermes-alivio-gateway`.
