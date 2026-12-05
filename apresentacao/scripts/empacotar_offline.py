"""Monta Apresentacao_Corredor_BHSL.html: a página de docs/ com o limite e as camadas embutidos (data URI).
Abre com duplo clique, sem servidor e sem internet para os dados (o satélite de fundo e o MapLibre ainda vêm da rede).
Uso: python scripts/empacotar_offline.py   (roda sozinho ou no fim de gerar_apresentacao.py)"""
import base64, glob, json, os

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(AQUI, 'docs')


def empacotar():
    emb = {}
    with open(os.path.join(DOCS, 'corredor.geojson'), 'rb') as f:
        emb['corredor.geojson'] = 'data:application/json;base64,' + base64.b64encode(f.read()).decode()
    for p in sorted(glob.glob(os.path.join(DOCS, 'camadas', '*.png'))):
        with open(p, 'rb') as f:
            emb['camadas/' + os.path.basename(p)] = 'data:image/png;base64,' + base64.b64encode(f.read()).decode()
    html = open(os.path.join(DOCS, 'index.html'), encoding='utf-8').read()
    marca = '<script>window.DADOS ='
    assert html.count(marca) == 1
    html = html.replace(marca, '<script>window.EMBUT = ' + json.dumps(emb, separators=(',', ':')) + ';</script>\n' + marca)
    saida = os.path.join(AQUI, 'Apresentacao_Corredor_BHSL.html')
    open(saida, 'w', encoding='utf-8').write(html)
    print(f'{saida}: {len(html) / 1e6:.1f} MB, {len(emb)} arquivos embutidos')


if __name__ == '__main__':
    empacotar()
