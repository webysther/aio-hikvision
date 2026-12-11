<div align="center">

# aiohikvision

[English](https://github.com/webysther/aio-hikvision/blob/main/README.md) · [中文](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md) · [Español](https://github.com/webysther/aio-hikvision/blob/main/README.es.md) · **Português** · [Français](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md) · [العربية](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md) · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · [Deutsch](https://github.com/webysther/aio-hikvision/blob/main/README.de.md) · [Italiano](https://github.com/webysther/aio-hikvision/blob/main/README.it.md)

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License](https://img.shields.io/pypi/l/aiohikvision)](https://github.com/webysther/aio-hikvision/blob/main/LICENSE)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

Biblioteca asyncio para dispositivos Hikvision: câmeras, gravadores e porteiros por
ISAPI, e as chamadas SIP dos porteiros com vídeo. Ela é toda tipada, não depende do Home
Assistant e instala só as partes que você usa. Ela quer ser a única biblioteca de que
os projetos Hikvision do Home Assistant precisam; a primeira a usá-la é a integração
[Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station).

Todo dispositivo que ela já conheceu funciona porque alguém mandou o relatório dele. O
seu pode ser o próximo: os passos abaixo levam cinco minutos.

## O seu dispositivo, passo a passo

### 1. Instale

```sh
pip install "aiohikvision[isapi]"
```

Python 3.13 ou mais novo. Cada parte da biblioteca é um extra, e a instalação padrão
não tem nenhuma dependência:

| Extra | Instala | Para |
|---|---|---|
| (nenhum) | nada | os modelos, como os dispositivos diferem (`behaviours`), os erros |
| `isapi` | aiohttp, yarl, defusedxml | `HikvisionClient`, `Device`, `DoorStation`: a API HTTP dos dispositivos |
| `rtp` | audioop-lts | RTP e G.711: o áudio das chamadas, nos dois sentidos |
| `rtsp` | av (PyAV) | o vídeo ao vivo (`camera.live()`, `LiveHub`); o vídeo de uma chamada, lido com PyAV (`VideoSource.PYAV`) |
| `sip` | `[rtp]`, aiosipua | as chamadas SIP dos porteiros |
| `crypto` | `[isapi]`, cryptography | os fluxos de programa criptografados das gravações |
| `video` | `[rtp,rtsp]`, aiortc 1.17.0 | o vídeo de uma chamada, recebido com aiortc (`VideoSource.AIORTC`; o `VideoSource.PYAV` precisa só do PyAV); o leitor de RTP do aiortc (`RtpParser.AIORTC`) |
| `all` | tudo | |

Uma parte usada sem o extra dela levanta `MissingExtra`, que diz o que instalar.

### 2. Conheça o seu dispositivo

`aiohikvision.connect(...)` lê, uma vez só e apenas com GET, quem o
dispositivo é, o que ele sabe fazer e como ele se comporta. Nada muda no dispositivo.

```python
import asyncio
import os
from pathlib import Path

import aiohikvision


async def main() -> None:
    async with aiohikvision.connect(
        os.environ["DEVICE_HOST"],
        os.environ["DEVICE_USERNAME"],
        os.environ["DEVICE_PASSWORD"],
        port=int(os.environ.get("DEVICE_PORT", "80")),
    ) as hik:
        print(hik.name, "·", hik.model, hik.firmware, "·", hik.kind)
        print(hik.supports)
        print(hik.camera, await hik.camera.stream_url(credentials=False))
        Path("picture.jpg").write_bytes(await hik.camera.snapshot())


asyncio.run(main())
```

Num porteiro DS-KD8003, ele imprime:

```text
Door Station · DS-KD8003-IME1(B) V3.7.3 build 260915 · door_station
Supports(snapshot=True, streaming=True, events=True, smart=False, ptz=False, two_way_audio=True, intercom=True, doors=True, holidays=False, inputs=4, outputs=2)
<Camera 1: 101, 102> rtsp://192.0.2.10:554/Streaming/Channels/101
```

Passe a sessão `aiohttp` da sua aplicação com `aiohikvision.connect(..., session=session)`.
`hik.camera` lista os streams dele (`camera.streams`), tira uma
foto (`snapshot()`) e dá o endereço RTSP de cada um (`stream_url()`).

## Eventos e controles

`hik.events` informa quais eventos o dispositivo notifica e acompanha seus estados. Eventos que deixam de chegar são desativados após cinco segundos; em dispositivos sem eventos, `hik.events` é `None`. Câmeras permitem consultar e alternar detecções com `detections()` e `switch()`. `hik.ports` lista entradas e saídas; `io_states()` consulta seus estados e `set_output()` controla uma saída. Também estão disponíveis discos, reinicialização, gravações, configurações de imagem, máscara de privacidade e PTZ.

### 3. Gere o relatório dele

O relatório é tudo o que a biblioteca lê do dispositivo e o que ela entende disso: os
documentos dele, **anonimizados** (sem conta, endereço, número de série, MAC nem os
nomes que você deu), os domínios que ele mostra e como a biblioteca cobre cada um, os
comportamentos que ela usa e por quê, e o que ela não reconheceu. Num terminal:

```sh
export AIOHIKVISION_PASSWORD='the password'   # or leave it out to be asked
python -m aiohikvision report 192.0.2.10 --username admin
```

```text
DS-KD8003-IME1(B) V3.7.3 build 260915 (VIS)
Domains: streaming (service), events (door_station), io (door_station), video_intercom (door_station), access_control (door_station), two_way_audio (door_station)
  talk_packet: 40ms (rule)
  alert_stream: multipart (default)
  call_status: advertised (default)
  triggers: event_triggers (default)
Report written to aiohikvision-report-DS-KD8003-IME1-B.json: read it, then attach it to https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml
```

As linhas com `!` são o que falta à biblioteca para o seu dispositivo: valores que ela
não reconhece, documentos que falharam ou a falta de uma regra para o seu modelo e
firmware. No seu próprio código, `await hik.report()` devolve o mesmo relatório
(`report.to_json()`).

### 4. Envie

Leia o arquivo antes: ele não deve ter nada da sua casa, e você pode tirar o que
preferir não compartilhar. Depois
[abra um relatório de dispositivo](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml),
anexe o arquivo e conte o que funciona e o que não funciona. Um relatório vira uma
fixture dos testes, uma regra para o seu modelo e firmware, e os serviços de que o seu
dispositivo precisa: a biblioteca melhora do mesmo jeito para todo dispositivo.

### 5. Quando algo dá errado

O log de depuração da biblioteca é curto e diz o que importa, uma vez só:

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

- como o dispositivo foi reconhecido: o modelo e o firmware dele, os domínios que ele
  mostra e como cada um é coberto, os comportamentos que não são os padrões e a regra
  que os definiu;
- os streams dele, quando são lidos pela primeira vez e quando mudam;
- cada requisição que falha, na primeira vez, e quando ela volta a responder; nenhuma
  linha para as requisições que funcionam.

Anexe esse log à issue, junto com o relatório. No Home Assistant, use **Habilitar log
de depuração** na integração: o log da biblioteca vem junto.

## Indo além

A biblioteca tem três níveis: `connect()` e `Hikvision` respondem às perguntas comuns de uma integração; `Device` e seus serviços oferecem recursos tipados por domínio; `IsapiLink` e os parsers dão acesso a cada documento ISAPI completo. Desça um nível quando precisar de mais controle. Cada nível superior usa apenas o imediatamente inferior.

Modelos e versões de firmware podem se comportar de formas diferentes. `Behaviours` descreve essas diferenças e `KNOWN_RULES` aplica regras observadas para cada dispositivo. Passe regras próprias a `connect(..., rules=...)`; `overrides=BehaviourPatch(...)` prevalece sobre todas elas. O código consulta o comportamento resolvido, não o modelo diretamente.

`hik.door_station` oferece portas, entradas, saídas, configurações e o alto-falante. As chamadas SIP são recebidas por `CallServer`, para que a aplicação possa atender, recusar ou desligar. Durante a chamada, `call.push(frame)` envia áudio G.711 e `CallServer(on_audio=...)` recebe o áudio do porteiro. São necessários pacotes RTP de 40 ms e G.711 como único codec SIP. Veja as decisões sobre [chamadas híbridas](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0001-hybrid-call.md), [áudio do porteiro por SIP](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0002-door-sound-over-sip.md) e os [resultados medidos](https://github.com/webysther/aio-hikvision/blob/main/docs/DEVICE_FINDINGS.md).

A biblioteca cobre identidade e recursos do dispositivo, câmeras e streams, eventos, detecções e E/S, gravações, configurações de imagem, PTZ, gravadores e chamadas SIP de porteiros. O vídeo ao vivo também está incluído: o RTSP é lido com PyAV e entregue em pedaços prontos para o WebCodecs do navegador (`camera.live()`, `LiveHub`; veja o [README em inglês](https://github.com/webysther/aio-hikvision/blob/main/README.md#live-video)). Guias de migração: [pyHik](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-pyhik.md), [hikvision_next](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-hikvision-next.md) e [projetos de interfone](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/intercom-projects.md).

Desenvolvimento: `uv sync`, `uv run pytest --cov`, `uv run mypy`, `uv run ruff check .` e `uv run ruff format --check .`. Os testes usam réplicas em `tests/fakes` e nunca acessam dispositivos reais.

Licença MIT, exceto as partes derivadas do [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge), que mantêm a [Apache License 2.0](https://github.com/yannik2480/hikvision_bridge/blob/main/LICENSE): a camada ISAPI, a autenticação digest e seus testes e réplicas. Hikvision é uma marca registrada de seu proprietário; este projeto não é afiliado. Mais detalhes no [README em inglês](https://github.com/webysther/aio-hikvision/blob/main/README.md).
