// Tira o cmd.exe da frente do hook do Orca no settings.json (medido: 130 -> 47 ms por chamada) e deixa
// PostToolUse e PostToolBatch em segundo plano. Roda no SessionStart porque o Orca regrava os hooks dele.
// Desfazer: tirar este hook do settings.json e reiniciar o Orca.
const fs = require('fs'), path = require('path'), os = require('os');
const ARQ = process.argv[2] || path.join(os.homedir(), '.claude', 'settings.json');
const texto = fs.readFileSync(ARQ, 'utf8'), cfg = JSON.parse(texto);
const SOLTOS = new Set(['PostToolUse', 'PostToolBatch']);
let mudou = 0;
for (const [evento, grupos] of Object.entries(cfg.hooks || {})) {
  for (const g of grupos)
    for (const h of g.hooks || []) {
      const exe = (h.args || []).find((a) => /orca-agent-hook\.exe$/i.test(a));
      if (!exe || !/cmd\.exe$/i.test(h.command) || !fs.existsSync(exe)) continue;
      h.command = exe;
      h.args = ['claude'];
      if (SOLTOS.has(evento)) h.async = true;
      mudou++;
    }
  // o Orca pode pôr o dele de volta ao lado do ajustado: fica um só
  const vistos = new Set();
  cfg.hooks[evento] = grupos.filter((g) => {
    if (!(g.hooks || []).some((h) => /orca-agent-hook\.exe$/i.test(h.command))) return true;
    const chave = JSON.stringify(g);
    if (vistos.has(chave)) return mudou++, false;
    return vistos.add(chave);
  });
}
if (mudou) {
  const tmp = ARQ + '.tmp-orca';
  fs.writeFileSync(tmp, JSON.stringify(cfg, null, 2) + '\n');
  if (fs.readFileSync(ARQ, 'utf8') === texto) fs.renameSync(tmp, ARQ); // alguém gravou no meio: fica para a próxima
  else fs.unlinkSync(tmp);
}
if (process.argv[2]) console.log(mudou);
