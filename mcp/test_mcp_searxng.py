"""Comportamento do MCP de busca: vez entre buscas, falha explícita e motor fora avisado."""
import asyncio
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("mcp_searxng", Path(__file__).with_name("mcp_searxng.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

RESPOSTA = {
    "results": [{"title": "Doc", "url": "https://doc.example/a", "content": "trecho"}],
    "unresponsive_engines": [["bing", "CAPTCHA"]],
}


def _fake(monkeypatch, chamadas, resposta=RESPOSTA):
    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, *a):
            return json.dumps(resposta).encode()

    def urlopen(url, timeout):
        chamadas.append(m.time.monotonic())
        if isinstance(resposta, Exception):
            raise resposta
        return Resp()

    monkeypatch.setattr(m.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(m, "INTERVALO", 0.3)
    monkeypatch.setattr(m, "_ultima", -1.0)


def test_buscas_disparadas_juntas_saem_uma_por_vez(monkeypatch):
    chamadas = []
    _fake(monkeypatch, chamadas)

    async def tres():
        return await asyncio.gather(*(m.web_search(f"q{i}") for i in range(3)))

    asyncio.run(tres())

    assert len(chamadas) == 3
    assert all(b - a >= 0.29 for a, b in zip(chamadas, chamadas[1:]))


def test_resultado_vem_enxuto_e_avisa_motor_fora(monkeypatch):
    _fake(monkeypatch, [])

    texto = asyncio.run(m.web_search("x"))

    assert texto.startswith("1. Doc\n   https://doc.example/a\n   trecho")
    assert texto.endswith("(Motores sem resposta: bing (CAPTCHA))")


def test_searxng_fora_vira_erro_e_nao_lista_vazia(monkeypatch):
    _fake(monkeypatch, [], OSError("connection refused"))

    texto = asyncio.run(m.web_search("x"))

    assert texto.startswith("ERROR: SearXNG em") and "connection refused" in texto


def test_noticias_so_quando_pedidas(monkeypatch):
    urls = []

    async def na_vez(url):
        urls.append(url)
        return RESPOSTA

    monkeypatch.setattr(m, "_na_vez", na_vez)

    asyncio.run(m.web_search("x"))
    asyncio.run(m.web_search("x", news=True))

    assert "categories" not in urls[0]
    assert "categories=news" in urls[1]
