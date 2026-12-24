"""Mede as esperas do Windows, do Claude Code, do Hermes e dos serviços locais (mediana, ms).

Uso: python medir-tudo.py <rótulo> [grupos...]   grupos: windows claude servicos hermes
MEDIR_REPO = repositório git usado nas medidas (padrão: a pasta atual). HINDSIGHT_BANCO = banco da memória.
Grava em resultados.json; "python medir-tudo.py comparar antes depois" imprime a tabela com o Δ em %.
"""
import json, os, statistics as st, subprocess, sys, time, urllib.request, shutil, ctypes
AQUI = os.path.dirname(os.path.abspath(__file__)); ARQ = os.path.join(AQUI, 'resultados.json')
CASA = os.path.expanduser('~'); REPO = os.environ.get('MEDIR_REPO', os.getcwd())
GIT = shutil.which('git'); NODE = r'C:\Program Files\nodejs\node.exe'
B = os.path.join(CASA, r'AppData\Local\hermes\git\bin\bash.exe'); CMD = r'C:\WINDOWS\System32\cmd.exe'
if not os.path.exists(B): B = r'C:\Program Files\Git\bin\bash.exe'
BANCO = os.environ.get('HINDSIGHT_BANCO', 'default')
PS = r'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe'
ORCA = os.path.join(CASA, r'.orca\agent-hooks\orca-agent-hook.exe')
NADA = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def cpu():
    a = [ctypes.c_ulonglong() for _ in range(3)]; b = [ctypes.c_ulonglong() for _ in range(3)]
    f = ctypes.windll.kernel32.GetSystemTimes
    f(*map(ctypes.byref, a)); time.sleep(3); f(*map(ctypes.byref, b))
    o, k, u = (b[i].value - a[i].value for i in range(3))
    return round(100 * (1 - o / (k + u)))


def programa(cmd, n=15, entrada=None, cwd=REPO, env=None):
    t = []
    for _ in range(n):
        a = time.perf_counter()
        subprocess.run(cmd, input=entrada, cwd=cwd, env=env, timeout=120, **NADA) if entrada is not None else \
            subprocess.run(cmd, stdin=subprocess.DEVNULL, cwd=cwd, env=env, timeout=120, **NADA)
        t.append((time.perf_counter() - a) * 1000)
    return t


def token_firecrawl():
    # Lido do contêiner na hora; não vai para arquivo nem para a tela.
    env = json.loads(subprocess.run(['docker', 'inspect', 'firecrawl-local'], capture_output=True, text=True).stdout)[0]['Config']['Env']
    return next(v.split('=', 1)[1] for v in env if v.startswith('FIRECRAWL_LOCAL_TOKEN='))


def web(url, corpo=None, n=5, prazo=90, token=None):
    t = []
    for _ in range(n):
        r = urllib.request.Request(url, json.dumps(corpo).encode() if corpo else None,
                                   {'Content-Type': 'application/json', **({'Authorization': 'Bearer ' + token} if token else {})})
        a = time.perf_counter()
        with urllib.request.urlopen(r, timeout=prazo) as x: x.read()
        t.append((time.perf_counter() - a) * 1000)
    return t


def windows():
    yield 'abrir PowerShell', lambda: programa([PS, '-NoProfile', '-NonInteractive', '-Command', 'exit'])
    yield 'abrir PowerShell com perfil', lambda: programa([PS, '-NonInteractive', '-Command', 'exit'], 7)
    yield 'abrir bash', lambda: programa([B, '-c', ':'])
    yield 'abrir node', lambda: programa([NODE, '-e', '0'])
    yield 'abrir python do repositório', lambda: programa([REPO + r'\.venv\Scripts\python.exe', '-c', '0'])
    yield 'git status', lambda: programa([GIT, 'status', '--short'])
    yield 'git log -20', lambda: programa([GIT, 'log', '--oneline', '-20'])
    yield 'git worktree list', lambda: programa([GIT, 'worktree', 'list'], 7)
    yield 'git grep', lambda: programa([GIT, 'grep', '-n', 'def lifespan'], 7)
    yield 'rg no repo', lambda: programa(['rg', '-n', 'def lifespan'], 7)
    yield 'gh --version', lambda: programa(['gh', '--version'], 7)


def claude():
    ses = {'session_id': 'medicao', 'cwd': REPO, 'transcript_path': '', 'tool_name': 'Read', 'tool_input': {}}
    ev = lambda e, **k: json.dumps({**ses, 'hook_event_name': e, **k}).encode()
    semorca = {k: v for k, v in os.environ.items() if not k.startswith('ORCA_')}
    H = os.path.join(CASA, r'.hindsight\coding-agents\dist') + '\\'
    argumentos = ['/d', '/v:off', '/c', '2>nul', ORCA, 'claude', '||', '(echo', '{}&', 'exit', '0)']
    yield 'hook do Orca (cmd + exe)', lambda: programa([CMD, *argumentos], entrada=ev('PostToolUse'))
    yield 'hook do Orca (exe direto)', lambda: programa([ORCA, 'claude'], entrada=ev('PostToolUse'))
    yield 'hook Hindsight por ferramenta', lambda: programa([NODE, H + 'claude-live-hook.js'], entrada=ev('PostToolUse'), env=semorca)
    yield 'hook da mensagem (busca na memória)', lambda: [programa([NODE, H + 'claude-hook.js'], 1, ev('UserPromptSubmit', session_id=f'medicao-{time.time_ns()}', prompt=p), env=semorca)[0] for p in (
        'como funciona o deploy?', 'por que os testes falham no Windows?', 'como o banco é migrado?', 'qual a regra de permissão?', 'onde ficam os logs?')]
    g = os.path.join(CASA, r'.claude\plugins\cache\claude-plugins-official\claude-security')
    g = os.path.join(g, sorted(os.listdir(g))[-1], 'hooks', 'hooks.sh').replace('\\', '/')
    yield 'guard do claude-security', lambda: programa([B, '-c', f'sh "{g}" guard || true'], entrada=ev('PreToolUse'))


def servicos():
    yield 'Hindsight: recall', lambda: web(f'http://127.0.0.1:8897/v1/default/banks/{BANCO}/memories/recall', {'query': 'como funciona o deploy', 'types': ['world', 'experience', 'observation']}, 7)
    yield 'SearXNG: busca', lambda: [web('http://127.0.0.1:8888/search?format=json&q=' + q, n=1)[0] for q in ('fastapi+lifespan', 'pymssql+timeout', 'git+fsmonitor+windows', 'powershell+startup+time', 'sqlite+wal+mode')]
    yield 'Firecrawl: ler página', lambda: [web(token=token_firecrawl(), n=1, url='http://127.0.0.1:3002/v2/scrape', corpo={'url': u, 'formats': ['markdown'], 'maxAge': 0})[0] for u in ('https://example.com', 'https://docs.python.org/3/library/subprocess.html', 'https://git-scm.com/docs/git-status', 'https://fastapi.tiangolo.com/advanced/events/', 'https://www.sqlite.org/wal.html')]


def hermes():
    import re
    log = os.path.join(CASA, r'AppData\Local\hermes\logs\agent.log'); res = {}
    for _ in range(4):
        ini = os.path.getsize(log)
        subprocess.run(['hermes', '-z', 'Responda só: ok'], cwd=REPO, stdin=subprocess.DEVNULL, timeout=240, **NADA); time.sleep(1)
        with open(log, encoding='utf-8', errors='replace') as f:
            f.seek(ini); m = [l for l in f if 'Turn timing' in l]
        for k in ('agent_ready', 'agent_build_ms', 'prompt_build_ms', 'first_delta'):
            v = m and re.search(k + r'=(\d+)', m[-1])
            if v: res.setdefault('Hermes: ' + k, []).append(int(v[1]))
    return res


def main():
    dados = json.load(open(ARQ, encoding='utf-8')) if os.path.exists(ARQ) else {}
    if sys.argv[1] == 'comparar':
        a, d = dados[sys.argv[2]], dados[sys.argv[3]]
        print('| Medida | Antes (ms) | Depois (ms) | Δ |\n|---|---|---|---|')
        for k in a:
            if k in d and isinstance(a[k], dict): x, y = a[k]['ms'], d[k]['ms']; print(f'| {k} | {x} | {y} | {100 * (y - x) / x:+.0f}% |')
        return
    r = dados.setdefault(sys.argv[1], {}); r['_cpu_inicio'] = cpu()
    grupos = sys.argv[2:] or ['windows', 'claude', 'servicos', 'hermes']
    for g in grupos:
        itens = {'windows': windows, 'claude': claude, 'servicos': servicos}.get(g)
        pares = ((n, f) for n, f in itens()) if itens else ((n, (lambda v=v: v)) for n, v in hermes().items())
        for n, f in pares:
            try: t = f(); r[n] = {'ms': round(st.median(t)), 'todas': [round(x) for x in t]}; print(n, r[n])
            except Exception as e: print(n, 'FALHOU', type(e).__name__, str(e)[:150])
    r['_cpu_fim'] = cpu(); json.dump(dados, open(ARQ, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('cpu', r['_cpu_inicio'], r['_cpu_fim'])


main()
