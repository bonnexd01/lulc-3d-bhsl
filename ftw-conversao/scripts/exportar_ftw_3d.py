"""Exporta os dados da página 3D "Talhões e conversão" (Fields of The World 2e × MapBiomas, 2018 a 2025).

Lê as camadas que o Artigo 9 gera em Resultados/ftw/camadas (ftw_conversao_pastagem_agricultura.py) e os rasters
de probabilidade de 2,5 m do FTW baixados em Dados/ftw/raster (ftw_baixar_recorte.py), e grava em
docs/ftw-conversao/dados/ os arquivos que a página carrega:
  hexagonos.geojson          índices do FTW por hexágono de 32 km² e área convertida por classe
  talhoes_2018/2025.geojson  talhões do FTW no corredor (score, área, classe de conversão)
  conversao.png              conversão 2018 a 2025 (MapBiomas Col. 11, 30 m), em Web Mercator
  hotspot_*.webp             probabilidades de talhão e de borda (2025) e variação 2018 a 2025, 10 m, Web Mercator
  limite.geojson, municipios.geojson, resumo.json
Também copia web/index.html para docs/ftw-conversao/index.html.

Uso: python -I exportar_ftw_3d.py
"""
from pathlib import Path
import json
import shutil

import geopandas as gpd
import matplotlib
import numpy as np
import rasterio
from PIL import Image
from shapely.ops import unary_union
from rasterio.warp import calculate_default_transform, reproject, Resampling, transform_bounds

AQUI = Path(__file__).resolve().parent
PASTA = AQUI.parent                      # lulc-3d-bhsl/ftw-conversao
REPO = PASTA.parent                      # lulc-3d-bhsl
GA = REPO.parents[1]                     # Revista GeoAtos
A9 = GA / 'Artigo 9 - Segmentacao Dossel Inventario Arboreo BHSL'
CAM = A9 / 'Resultados' / 'ftw' / 'camadas'
RAST = A9 / 'Dados' / 'ftw' / 'raster'
D25 = GA / 'Mapa Uso do Solo Corredor 2025' / 'dados'
DOCS = REPO / 'docs' / 'ftw-conversao'
OUT = DOCS / 'dados'
OUT.mkdir(parents=True, exist_ok=True)
CRS = 31981
CEL = (786720, 8167470, 806730, 8187480)   # célula do hotspot do Artigo 9
CORES_CONV = {1: (227, 168, 29), 2: (194, 24, 91), 3: (123, 63, 160)}
NOMES = {"Poxoreo": "Poxoréu", "Rondonopolis": "Rondonópolis", "Santo Antonio Do Leverger": "Santo Antônio do Leverger",
         "Sao Jose Do Povo": "São José do Povo", "Sao Pedro Da Cipa": "São Pedro da Cipa", "Dom Aquino": "Dom Aquino"}


def gj(gdf, nome, casas=6):
    p = OUT / nome
    gdf.to_crs(4326).to_file(p, driver='GeoJSON', COORDINATE_PRECISION=casas, RFC7946='YES')
    print(f'{nome}: {len(gdf)} feições, {p.stat().st_size / 1e6:.2f} MB')


def para_mercator(arr, transform, crs, res, resampling=Resampling.nearest, nodata=0):
    """Reprojeta para EPSG:3857 e devolve o array e os 4 cantos em lon/lat (ordem do image source do MapLibre)."""
    h, w = arr.shape
    west, south, east, north = rasterio.transform.array_bounds(h, w, transform)
    t2, w2, h2 = calculate_default_transform(crs, 3857, w, h, left=west, bottom=south, right=east, top=north, resolution=res)
    out = np.full((h2, w2), nodata, arr.dtype)
    reproject(arr, out, src_transform=transform, src_crs=crs, dst_transform=t2, dst_crs=3857, resampling=resampling,
              src_nodata=nodata, dst_nodata=nodata)
    xmin, ymax = t2.c, t2.f
    xmax, ymin = xmin + t2.a * w2, ymax + t2.e * h2
    lo0, la0, lo1, la1 = transform_bounds(3857, 4326, xmin, ymin, xmax, ymax)
    cantos = [[lo0, la1], [lo1, la1], [lo1, la0], [lo0, la0]]
    return out, [[round(x, 7), round(y, 7)] for x, y in cantos]


def png(rgba, nome):
    Image.fromarray(rgba, 'RGBA').save(OUT / nome, optimize=True)
    print(f'{nome}: {rgba.shape[1]} x {rgba.shape[0]} px, {(OUT / nome).stat().st_size / 1e6:.2f} MB')


def webp(rgba, nome):
    Image.fromarray(rgba, 'RGBA').save(OUT / nome, quality=85, method=6)
    print(f'{nome}: {rgba.shape[1]} x {rgba.shape[0]} px, {(OUT / nome).stat().st_size / 1e6:.2f} MB')


def main():
    # ---------------- vetores ----------------
    cor = gpd.read_file(D25 / 'CESL_V01_limite_corredor.geojson').to_crs(CRS)
    gj(cor[['geometry']].assign(geometry=cor.geometry.simplify(20)), 'limite.geojson', 5)
    mun = gpd.read_file(D25 / 'BHSL_municipios.geojson').to_crs(CRS)
    def poligonal(g):   # a simplificação pode gerar GeometryCollection; fica só a parte poligonal
        g = g.simplify(60)
        if g.geom_type == 'GeometryCollection':
            g = unary_union([p for p in g.geoms if p.geom_type in ('Polygon', 'MultiPolygon')])
        return g
    rot = gpd.GeoSeries(mun.geometry.representative_point(), crs=CRS).to_crs(4326)
    mun = gpd.GeoDataFrame({'nome': [NOMES.get(n, n) for n in mun.ADM2_NAME], 'lon': rot.x.round(5), 'lat': rot.y.round(5)},
                           geometry=[poligonal(g) for g in mun.geometry], crs=CRS)
    gj(mun, 'municipios.geojson', 5)

    hx = gpd.read_file(CAM / 'hexagonos.gpkg')
    conv = hx[['ha_conv1', 'ha_conv2', 'ha_conv3']].to_numpy()
    hx['dom'] = np.where(conv.sum(1) > 0, conv.argmax(1) + 1, 0)
    keep = ['count', 'area_ha', 'avg_score', 'pct_conv_ftw', 'avg_size', 'ha_convertido', 'ha_conv1', 'ha_conv2', 'ha_conv3', 'dom']
    for c in keep:
        hx[c] = hx[c].astype(float).round(2)
    hx['count'] = hx['count'].fillna(0).astype(int)
    hx['dom'] = hx['dom'].astype(int)
    gj(hx[keep + ['geometry']], 'hexagonos.geojson', 6)

    for ano in (2018, 2025):
        f = gpd.read_file(CAM / f'talhoes_ftw_{ano}.gpkg')
        f = f.clip(cor)
        f = f[~f.geometry.is_empty & f.geometry.notna()].copy()
        f['geometry'] = f.geometry.simplify(3, preserve_topology=True)
        g = gpd.GeoDataFrame({'s': f.score.astype(int), 'a': f.area_ha.round(2)}, geometry=f.geometry, crs=CRS)
        if ano == 2025:
            g['c'] = np.where(f.em_conversao.astype(bool), f.classe_conv.astype(int), 0)
            g['n'] = f.novo_desde_2018.astype(bool).astype(int)
        gj(g, f'talhoes_{ano}.geojson', 5)

    # ---------------- conversão (30 m) ----------------
    with rasterio.open(CAM / 'conversao_2018_2025.tif') as s:
        cv, tr = s.read(1), s.transform
    m, cantos_conv = para_mercator(cv, tr, CRS, 30)
    rgba = np.zeros(m.shape + (4,), np.uint8)
    for k, c in CORES_CONV.items():
        rgba[m == k] = (*c, 255)
    png(rgba, 'conversao.png')

    # ---------------- hotspot: probabilidades de 2,5 m reamostradas a 10 m ----------------
    TH = rasterio.transform.from_origin(CEL[0], CEL[3], 10, 10)
    n = int((CEL[2] - CEL[0]) / 10)

    def prob(ano):
        dst = np.zeros((2, n, n), np.float32)
        for f in sorted((RAST / str(ano)).glob('*_hotspot.tif')):
            with rasterio.open(f) as s:
                tmp = np.full((2, n, n), np.nan, np.float32)
                reproject(s.read().astype(np.float32), tmp, src_transform=s.transform, src_crs=s.crs, dst_transform=TH,
                          dst_crs=CRS, resampling=Resampling.average, dst_nodata=np.nan)
                dst = np.where(np.isnan(tmp), dst, np.maximum(dst, tmp))
        return dst / 255

    p18, p25 = prob(2018), prob(2025)
    camadas = {'field': (p25[0], 'YlGn', 0, 1), 'boundary': (p25[1], 'magma_r', 0, 1), 'delta': (p25[0] - p18[0], 'RdBu_r', -1, 1)}
    cantos_hot = None
    for nome, (arr, cm, lo, hi) in camadas.items():
        v = np.clip((arr - lo) / (hi - lo), 0, 1)
        rgba = (matplotlib.colormaps[cm](v) * 255).astype(np.uint8)
        forca = np.abs(arr) if nome == 'delta' else arr
        rgba[..., 3] = (np.clip(forca * 3.0, 0, 1) * 235).astype(np.uint8)   # transparente onde o índice é baixo
        canais = []
        for b in range(4):
            mb, cantos_hot = para_mercator(np.ascontiguousarray(rgba[..., b]), TH, CRS, 10, Resampling.nearest, nodata=0)
            canais.append(mb)
        webp(np.dstack(canais), f'hotspot_{nome}.webp')

    # ---------------- números ----------------
    res = json.loads((A9 / 'Resultados' / 'ftw' / 'resumo_ftw.json').read_text(encoding='utf-8'))
    res['imagens'] = {'conversao': cantos_conv, 'hotspot': cantos_hot}
    res['hotspot_bbox_utm'] = CEL
    (OUT / 'resumo.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    shutil.copy(PASTA / 'web' / 'index.html', DOCS / 'index.html')
    print('pronto:', DOCS)


if __name__ == '__main__':
    main()
