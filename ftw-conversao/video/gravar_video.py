"""Grava o vídeo do hexágono (LinkedIn, 1080 x 1350, 30 fps) a partir da página 3D, quadro a quadro.

Serve o repositório por HTTP, abre docs/ftw-conversao/index.html no Chromium (Playwright), injeta video/cena.js,
e para cada quadro posiciona a câmera e as camadas, espera o mapa terminar de desenhar e captura a tela.
Os quadros vão direto para o ffmpeg (H.264, yuv420p, faixa de áudio muda para compatibilidade).

Uso:
  python -I video/gravar_video.py --teste 0 6 11 17 22 28 33   # só quadros soltos em video/saida/teste_*.jpg
  python -I video/gravar_video.py                              # vídeo completo em video/saida/
"""
from pathlib import Path
import argparse
import functools
import http.server
import json
import subprocess
import threading
import time

from playwright.sync_api import sync_playwright

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parents[1]
SAIDA = AQUI / 'saida'
SAIDA.mkdir(exist_ok=True)
PORTA = 8790
W, H, FPS = 1080, 1350, 30

ESPERA_IDLE = """t => { VID.quadro(t); return new Promise(r => { let ok = false; const fim = () => { if (!ok) { ok = true; r(); } };
  map.once('idle', fim); setTimeout(fim, 20000); map.triggerRepaint(); }); }"""


class Quieto(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def servidor():
    h = functools.partial(Quieto, directory=str(REPO))
    s = http.server.ThreadingHTTPServer(('127.0.0.1', PORTA), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def abrir(p):
    nav = None
    for kw in ({}, {'channel': 'chrome'}, {'channel': 'msedge'}):
        try:
            nav = p.chromium.launch(headless=True, args=['--ignore-gpu-blocklist', '--enable-gpu-rasterization',
                                                         '--use-angle=d3d11', '--enable-unsafe-swiftshader'], **kw)
            break
        except Exception as e:   # navegador do Playwright não instalado: usa o Chrome/Edge do sistema
            print('não abriu', kw or 'chromium do playwright', '-', str(e).splitlines()[0])
    pg = nav.new_page(viewport={'width': W, 'height': H}, device_scale_factor=1)
    pg.on('console', lambda m: m.type == 'error' and print('console:', m.text))
    pg.goto(f'http://127.0.0.1:{PORTA}/docs/ftw-conversao/index.html', wait_until='load')
    pg.wait_for_selector('#carregando.fim', state='attached', timeout=120000)
    print('WebGL:', pg.evaluate("(() => { const g = document.createElement('canvas').getContext('webgl'); "
                                "const e = g.getExtension('WEBGL_debug_renderer_info'); return e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : '?'; })()"))
    pg.add_script_tag(path=str(AQUI / 'cena.js'))
    hexd = json.loads((AQUI / 'dados' / 'hex.json').read_text(encoding='utf-8'))
    info = pg.evaluate('h => VID.preparar(h)', hexd)
    print('câmeras:', json.dumps(info['CAM']))
    return nav, pg, info['DUR']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--teste', nargs='*', type=float)
    ap.add_argument('--nome', default='video_hexagono_linkedin')
    a = ap.parse_args()
    srv = servidor()
    with sync_playwright() as p:
        nav, pg, dur = abrir(p)
        if a.teste is not None:
            for t in a.teste:
                pg.evaluate(ESPERA_IDLE, t)
                pg.screenshot(path=str(SAIDA / f'teste_{t:05.1f}.jpg'), type='jpeg', quality=90)
                print('teste', t)
        else:
            n = int(round(dur * FPS))
            mp4 = SAIDA / f'{a.nome}.mp4'
            ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', str(FPS), '-i', '-',
                                   '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
                                   '-map', '0:v', '-map', '1:a', '-shortest', '-c:v', 'libx264', '-preset', 'slow', '-crf', '17',
                                   '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-r', str(FPS), '-c:a', 'aac', '-b:a', '128k',
                                   '-movflags', '+faststart', str(mp4)], stdin=subprocess.PIPE)
            t0 = time.time()
            for i in range(n):
                pg.evaluate(ESPERA_IDLE, i / FPS)
                ff.stdin.write(pg.screenshot(type='jpeg', quality=95))
                if i % 90 == 0:
                    print(f'quadro {i}/{n}  {time.time() - t0:.0f} s', flush=True)
            ff.stdin.close()
            ff.wait()
            print('pronto:', mp4, f'{mp4.stat().st_size / 1e6:.1f} MB', f'{time.time() - t0:.0f} s')
        nav.close()
    srv.shutdown()


if __name__ == '__main__':
    main()
