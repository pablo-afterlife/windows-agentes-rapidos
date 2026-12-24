"""Reordenador do Hindsight no vídeo integrado (OpenVINO), no protocolo TEI: GET /info, GET /health, POST /rerank.

Só escuta em 127.0.0.1; o contêiner chega por host.docker.internal. Devolve logits, como os provedores
"local" e "onnx" do Hindsight (o recall aplica a sigmoide). Se este serviço cair, o Hindsight usa sozinho o
membro 1 da cadeia, que é o mesmo modelo no processador do contêiner. Quem sobe: local-stack-watchdog.ps1.
Teste: python servidor.py --teste
"""
import json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import numpy as np
import openvino as ov
from tokenizers import Tokenizer

AQUI = os.path.dirname(os.path.abspath(__file__)); MODELO = 'hindsight-ai/hs-rerank-1'
PORTA, LOTE, MAX_TOKENS, PASSO = 8898, 4, 1024, 64
tok = Tokenizer.from_file(os.path.join(AQUI, 'modelo', 'tokenizer.json'))
tok.enable_truncation(MAX_TOKENS); tok.no_padding()
nucleo = ov.Core(); nucleo.set_property({'CACHE_DIR': os.path.join(AQUI, 'cache')})
DISP = 'GPU' if 'GPU' in nucleo.available_devices else 'CPU'
rede = nucleo.compile_model(os.path.join(AQUI, 'modelo', 'model.onnx'), DISP,
                            {'PERFORMANCE_HINT': 'LATENCY', **({'INFERENCE_PRECISION_HINT': 'f16'} if DISP == 'GPU' else {})})
pedido, vez = rede.create_infer_request(), threading.Lock()
PAD = tok.token_to_id('<pad>') or 0


def notas(pergunta, textos):
    cod = tok.encode_batch([(pergunta, t) for t in textos]); saida = np.zeros(len(textos))
    ordem = sorted(range(len(cod)), key=lambda i: len(cod[i].ids))
    for k in range(0, len(ordem), LOTE):
        ix = ordem[k:k + LOTE]; largura = -(-max(len(cod[i].ids) for i in ix) // PASSO) * PASSO
        ids = np.full((LOTE, largura), PAD, np.int64); masc = np.zeros((LOTE, largura), np.int64); masc[:, 0] = 1
        for linha, i in enumerate(ix):
            n = len(cod[i].ids); ids[linha, :n] = cod[i].ids; masc[linha, :n] = 1
        with vez:
            r = pedido.infer({'input_ids': ids, 'attention_mask': masc})[rede.outputs[0]].reshape(LOTE, -1)[:, 0].copy()
        saida[ix] = r[:len(ix)]
    if not np.isfinite(saida).all():
        raise ValueError('nota inválida')  # vira 500 e o Hindsight passa para o membro reserva
    return saida


class Pedido(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'; timeout = 60

    def responde(self, codigo, corpo):
        b = json.dumps(corpo).encode(); self.send_response(codigo); self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        self.responde(*((200, {'model_id': MODELO, 'dispositivo': DISP}) if self.path in ('/info', '/health') else (404, {})))

    def do_POST(self):
        d = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        if self.path != '/rerank': return self.responde(404, {})
        try:
            d = json.loads(d); n = notas(d['query'], d['texts'])
        except Exception as e:
            return self.responde(500, {'error': f'{type(e).__name__}: {e}', 'error_type': 'backend'})
        self.responde(200, [{'index': int(i), 'score': float(n[i])} for i in np.argsort(-n, kind='stable')])

    def log_message(self, *a): pass


def aquece():
    for largura in range(PASSO, MAX_TOKENS + 1, PASSO):  # compila cada largura uma vez; o cache guarda
        with vez: pedido.infer({'input_ids': np.ones((LOTE, largura), np.int64), 'attention_mask': np.ones((LOTE, largura), np.int64)})


if __name__ == '__main__':
    if '--teste' in sys.argv:
        t = ['O deploy usa ECS com troca de turno.', 'Receita de bolo de cenoura.', 'x ' * 3000, 'Deploy do portal na AWS.', 'Gato.']
        a = notas('como é o deploy do portal?', t)
        assert a.argmin() != 0 and a[0] > a[1] and a[3] > a[4], a
        assert np.allclose(a[:1], notas('como é o deploy do portal?', t[:1]), atol=0.15), 'o lote muda a nota'
        t0 = time.time(); aquece(); print('ok', DISP, a.round(2), f'aquece {time.time() - t0:.1f}s'); sys.exit()
    s = ThreadingHTTPServer(('127.0.0.1', PORTA), Pedido); threading.Thread(target=aquece, daemon=True).start(); s.serve_forever()
