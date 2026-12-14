"""Prepara os dados do vídeo do hexágono (LinkedIn): o hexágono de 32 km² com mais conversão no corredor.

Grava em video/dados/:
  hex.json                 geometria do hexágono, máscara, centro, cantos das imagens e números
  mb_000.png ... mb_NNN.png cobertura MapBiomas dentro do hexágono, de 2018 (000) a 2025 (NNN), com a troca
                           varrendo de oeste para leste
  conv.png                 pixels convertidos 2018 a 2025 (classes 1 a 3)
  talhoes_hex.geojson      talhões do FTW 2025 recortados pelo hexágono

Uso: python -I video/preparar_hexagono.py
"""
from pathlib import Path
import json
import sys

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.warp import Resampling
from rasterio.windows import from_bounds
from PIL import Image
from shapely.geometry import box, mapping

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / 'scripts'))
from exportar_ftw_3d import CAM, CRS, CORES_CONV, D25, DOCS, GA, para_mercator  # noqa: E402

OUT = AQUI / 'dados'
OUT.mkdir(exist_ok=True)
MB_STACK = GA / 'Artigo 2 - Desmatamento BHSL 2014-2024' / 'RSL' / 'GEE_exports' / 'BHSL_MB11_2014_2024_stack.tif'
MB_2025 = D25 / 'CESL_MB11_2025.tif'
N_PASSOS = 40
HA_PX = 0.09

# grupos de exibição (MapBiomas Col. 11) e cores
GRUPOS = [  # (id, nome, classes, cor)
    (1, 'formação florestal', [3, 5, 6, 49], (31, 111, 58)),
    (2, 'formação savânica', [4], (95, 174, 90)),
    (3, 'formação campestre e área úmida', [11, 12, 29, 50], (168, 196, 106)),
    (4, 'pastagem', [15], (240, 200, 80)),
    (5, 'agricultura', [18, 19, 39, 20, 40, 62, 41, 36, 46, 47, 35, 48], (213, 85, 156)),
    (6, 'mosaico de usos', [21], (214, 196, 160)),
    (7, 'área urbana e não vegetada', [22, 23, 24, 25, 30], (190, 80, 70)),
    (8, 'água', [26, 31, 33], (59, 125, 216)),
]
NATIVA = (1, 2, 3)


def agrupar(m):
    g = np.full(m.shape, 9, np.uint8)
    for gid, _, cls, _ in GRUPOS:
        g[np.isin(m, cls)] = gid
    return g


def colorir(g):
    rgba = np.zeros(g.shape + (4,), np.uint8)
    for gid, _, _, cor in GRUPOS:
        rgba[g == gid] = (*cor, 255)
    rgba[g == 9] = (150, 150, 150, 255)
    return rgba


def ler(path, bounds, banda=1):
    with rasterio.open(path) as s:
        if isinstance(banda, str):
            banda = s.descriptions.index(banda) + 1
        w = from_bounds(*bounds, transform=s.transform).round_offsets().round_lengths()
        return s.read(banda, window=w), s.window_transform(w)


def main():
    hx = gpd.read_file(CAM / 'hexagonos.gpkg').to_crs(CRS)
    i = int(hx.ha_convertido.astype(float).idxmax())
    h = hx.loc[i]
    geom = h.geometry
    b = geom.buffer(9000).bounds   # imagem bem maior que o hexágono: com relevo, imagens pequenas são cortadas nos limites de tile
    m18, tr = ler(MB_STACK, b, 'classification_2018')
    m25, tr25 = ler(MB_2025, b)
    cv, trc = ler(CAM / 'conversao_2018_2025.tif', b)
    assert m18.shape == m25.shape == cv.shape and np.allclose(tr, tr25) and np.allclose(tr, trc), 'grades diferentes'

    dentro = geometry_mask([geom], m18.shape, tr, invert=True)
    g18, g25 = agrupar(m18), agrupar(m25)
    g18[~dentro] = 0
    g25[~dentro] = 0
    cv = np.where(dentro, cv, 0).astype(np.uint8)

    # ordem da troca: varredura de oeste para leste com um pouco de ruído
    rng = np.random.default_rng(7)
    cols = np.broadcast_to(np.arange(m18.shape[1])[None, :], m18.shape).astype(np.float32)
    lin = np.broadcast_to(np.arange(m18.shape[0])[:, None], m18.shape).astype(np.float32)
    t = cols + 0.35 * lin + rng.normal(0, 4, m18.shape)
    t = (t - t[dentro].min()) / (t[dentro].max() - t[dentro].min())
    t = (np.clip(t, 0, 1) * 254 + 1).astype(np.uint8)
    t[~dentro] = 0

    g18m, cantos = para_mercator(g18, tr, CRS, 30)
    g25m, _ = para_mercator(g25, tr, CRS, 30)
    tm, _ = para_mercator(t, tr, CRS, 30)
    cvm, _ = para_mercator(cv, tr, CRS, 30)
    c18, c25 = colorir(g18m), colorir(g25m)
    c18[g18m == 0, 3] = 0
    c25[g25m == 0, 3] = 0
    for k in range(N_PASSOS + 1):
        lim = 1 + 254 * k / N_PASSOS
        troca = (tm > 0) & (tm <= lim)
        img = np.where(troca[..., None], c25, c18)
        Image.fromarray(img, 'RGBA').save(OUT / f'mb_{k:03d}.png', optimize=True)
    rc = np.zeros(cvm.shape + (4,), np.uint8)
    for k, c in CORES_CONV.items():
        rc[cvm == k] = (*c, 255)
    Image.fromarray(rc, 'RGBA').save(OUT / 'conv.png', optimize=True)
    print('imagens:', g18m.shape, 'cantos', cantos)

    # números do hexágono (na grade original de 30 m)
    area = {}
    for ano, g in ((2018, g18), (2025, g25)):
        area[ano] = {nome: round(float((g[dentro] == gid).sum() * HA_PX), 1) for gid, nome, _, _ in GRUPOS}
        area[ano]['vegetação nativa'] = round(float(np.isin(g[dentro], NATIVA).sum() * HA_PX), 1)
    conv_ha = {k: round(float((cv == k).sum() * HA_PX), 1) for k in (1, 2, 3)}

    # talhões do FTW 2025 dentro do hexágono
    t25 = gpd.read_file(DOCS / 'dados' / 'talhoes_2025.geojson').to_crs(CRS)
    th = gpd.clip(t25, geom)
    th = th[~th.geometry.is_empty].copy()
    th.to_crs(4326).to_file(OUT / 'talhoes_hex.geojson', driver='GeoJSON', COORDINATE_PRECISION=6, RFC7946='YES')

    mun = gpd.read_file(D25 / 'BHSL_municipios.geojson').to_crs(CRS)
    c = geom.centroid
    nomes = {"Poxoreo": "Poxoréu", "Rondonopolis": "Rondonópolis", "Sao Jose Do Povo": "São José do Povo",
             "Sao Pedro Da Cipa": "São Pedro da Cipa", "Santo Antonio Do Leverger": "Santo Antônio do Leverger"}
    m_ = mun[mun.contains(c)]
    municipio = nomes.get(m_.ADM2_NAME.iloc[0], m_.ADM2_NAME.iloc[0]) if len(m_) else ''

    g4326 = gpd.GeoSeries([geom], crs=CRS).to_crs(4326).iloc[0]
    mundo = box(-75, -35, -34, 6)
    mascara = mundo.difference(g4326)
    cx, cy = gpd.GeoSeries([c], crs=CRS).to_crs(4326).iloc[0].coords[0]
    minx, miny, maxx, maxy = geom.bounds
    dados = {
        'hexagono': mapping(g4326), 'mascara': mapping(mascara), 'centro': [round(cx, 6), round(cy, 6)],
        'largura_m': round(maxx - minx), 'altura_m': round(maxy - miny),
        'cantos': cantos, 'n_passos': N_PASSOS, 'municipio': municipio,
        'area_ha': area, 'conversao_ha': conv_ha,
        'pct_conv_com_ftw': round(float(h.pct_conv_ftw), 1), 'talhoes_ftw_2025': int(len(th)),
        'grupos': [[gid, nome, '#%02x%02x%02x' % cor] for gid, nome, _, cor in GRUPOS],
    }
    (OUT / 'hex.json').write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({k: dados[k] for k in ('centro', 'largura_m', 'municipio', 'area_ha', 'conversao_ha',
                                            'pct_conv_com_ftw', 'talhoes_ftw_2025')}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
