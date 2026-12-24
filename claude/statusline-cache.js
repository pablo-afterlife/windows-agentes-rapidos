// Barra de status do Claude Code: chama a do Orca (que só envia o limite de uso
// para o Orca e não escreve nada) e mostra quando o cache da conversa vence.
// A do Orca abre 5 programas (cmd, conhost, more, findstr, curl) e o Defender examina cada um:
// só é chamada quando o limite de uso desta sessão mudou desde o último envio.
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');

const ORCA = path.join(os.homedir(), '.orca', 'agent-hooks', 'claude-statusline.cmd');
const TAIL = 512 * 1024;

const raw = fs.readFileSync(0, 'utf8');

function limiteNovo() {
  const p = JSON.parse(raw);
  if (!p.rate_limits || !process.env.ORCA_PANE_KEY) return null;
  const arquivo = path.join(os.tmpdir(), `claude-limite-enviado-${p.session_id}.json`);
  const atual = JSON.stringify(p.rate_limits);
  try {
    if (fs.readFileSync(arquivo, 'utf8') === atual) return null;
    // O script do Orca descarta envio a menos de 15 s do anterior: espera a próxima atualização.
    if (Date.now() - fs.statSync(arquivo).mtimeMs < 16000) return null;
  } catch {}
  return { arquivo, atual };
}

try {
  const novo = fs.existsSync(ORCA) && limiteNovo();
  if (novo) {
    const r = spawnSync('cmd.exe', ['/d', '/c', ORCA], {
      input: raw, stdio: ['pipe', 'ignore', 'ignore'], timeout: 4000, windowsHide: true,
    });
    if (r.status === 0) fs.writeFileSync(novo.arquivo, novo.atual);
  }
} catch {}

function ultimaResposta(caminho) {
  const fd = fs.openSync(caminho, 'r');
  try {
    const tam = fs.fstatSync(fd).size;
    const ini = Math.max(0, tam - TAIL);
    const buf = Buffer.alloc(tam - ini);
    fs.readSync(fd, buf, 0, buf.length, ini);
    const linhas = buf.toString('utf8').split('\n');
    for (let i = linhas.length - 1; i >= 0; i--) {
      if (!linhas[i].includes('"usage"')) continue;
      try {
        const d = JSON.parse(linhas[i]);
        const u = d.type === 'assistant' && d.message && d.message.usage;
        if (u && d.timestamp) return { quando: new Date(d.timestamp), u };
      } catch {}
    }
  } finally {
    fs.closeSync(fd);
  }
  return null;
}

const hora = (d) => d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
const cor = (c, s) => `\x1b[${c}m${s}\x1b[0m`;

try {
  const p = JSON.parse(raw);
  const r = p.transcript_path && ultimaResposta(p.transcript_path);
  if (!r) process.exit(0);
  const { quando, u } = r;
  const cc = u.cache_creation || {};
  const ttlMin = (cc.ephemeral_5m_input_tokens || 0) > 0 && !(cc.ephemeral_1h_input_tokens > 0) ? 5 : 60;
  const vence = new Date(quando.getTime() + ttlMin * 60000);
  const falta = Math.round((vence - Date.now()) / 60000);
  const ctx = (u.input_tokens || 0) + (u.cache_read_input_tokens || 0) + (u.cache_creation_input_tokens || 0);
  const ctxTxt = `contexto ${Math.round(ctx / 1000)}k`;
  let txt;
  if (falta <= 0) txt = cor('31', `cache vencido desde ${hora(vence)} · a próxima mensagem relê tudo`);
  else if (falta < 10) txt = cor('33', `cache vence ${hora(vence)} · faltam ${falta} min`);
  else txt = cor('2', `cache vence ${hora(vence)} · faltam ${falta} min`);
  process.stdout.write(`${txt}${cor('2', ' · ' + ctxTxt)}`);
} catch {}
