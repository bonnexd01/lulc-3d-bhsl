"""
Gera a página de apresentação do projeto (docs/index.html) e as camadas do mapa (docs/camadas/).

Os números vêm dos mesmos arquivos que alimentam os três visualizadores 3D e os artigos:
  - Artigo 2 (uso e cobertura, MapBiomas Col. 11): DADOS.numeros do visualizador lulc-3d-bhsl
  - Artigo 6 (fragmentação e conectividade):       DADOS.numeros do fragconn-3d-bhsl + resultados/*.csv|json
  - Artigo 3 (ICEA, altura do dossel):             DADOS.numeros do icea-canopy-3d-bhsl + resultados/resumo_numeros.md
Nenhum número é digitado à mão no modelo: o modelo tem só o marcador /*__DADOS__*/.

Camadas: os GeoTIFFs são reprojetados para Web Mercator (EPSG:3857) numa grade comum de ~60 m e salvos como
PNG de paleta (fundo transparente). Como a grade é Mercator, os quatro cantos bastam para o MapLibre
posicionar a imagem sem distorção.

Uso:  python scripts/gerar_apresentacao.py [--raiz <pasta que contém as pastas dos artigos>]
"""
import argparse, json, math, os, re
import numpy as np, pandas as pd, rasterio
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_origin
from PIL import Image
import geopandas as gpd

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument('--raiz', default=os.path.dirname(AQUI), help='pasta que contém as pastas dos artigos')
ap.add_argument('--res', type=float, default=60.0, help='resolução das camadas no terreno (m)')
arg = ap.parse_args()
A2 = os.path.join(arg.raiz, 'Artigo 2 - Desmatamento BHSL 2014-2024')
A3 = os.path.join(arg.raiz, 'Artigo 3 - Indice Estrutura Arborea BHSL')
A6 = os.path.join(arg.raiz, 'Artigo 6 - Fragmentacao Conectividade Corredor BHSL')
DOCS = os.path.join(AQUI, 'docs'); CAM = os.path.join(DOCS, 'camadas'); os.makedirs(CAM, exist_ok=True)
log = lambda *a: print('·', *a, flush=True)


def dados_visualizador(caminho):
    s = open(caminho, encoding='utf-8').read()
    i = s.index('window.DADOS = ') + len('window.DADOS = '); j = s.index(';</script>', i)
    return json.loads(s[i:j])


# ---------------- grade comum em Web Mercator ----------------
STACK = os.path.join(A2, 'RSL', 'GEE_exports', 'BHSL_MB11_2014_2024_stack.tif')
with rasterio.open(STACK) as r:
    lon0, lat0, lon1, lat1 = transform_bounds(r.crs, 'EPSG:4326', *r.bounds)
lat_c = (lat0 + lat1) / 2
px = arg.res / math.cos(math.radians(lat_c))           # metros de Mercator por pixel na latitude do corredor
x0, y0, x1, y1 = transform_bounds('EPSG:4326', 'EPSG:3857', lon0, lat0, lon1, lat1)
W, H = int(math.ceil((x1 - x0) / px)), int(math.ceil((y1 - y0) / px))
T3857 = from_origin(x0, y1, px, px)
bl = transform_bounds('EPSG:3857', 'EPSG:4326', x0, y1 - H * px, x0 + W * px, y1)
CANTOS = [[bl[0], bl[3]], [bl[2], bl[3]], [bl[2], bl[1]], [bl[0], bl[1]]]   # NO, NE, SE, SO (ordem do MapLibre)
log(f'grade {W} x {H} px de {px:.1f} m (Mercator)')


def para_grade(caminho, banda=1, resamp=Resampling.mode, nodata=None, dtype=None):
    with rasterio.open(caminho) as r:
        a = r.read(banda)
        dt = dtype or a.dtype
        nd = nodata if nodata is not None else (r.nodata if r.nodata is not None else 0)
        out = np.full((H, W), nd, dtype=dt)
        reproject(a, out, src_transform=r.transform, src_crs=r.crs, src_nodata=nd, dst_transform=T3857,
                  dst_crs='EPSG:3857', dst_nodata=nd, resampling=resamp)
    return out


def hex2rgb(h): h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def salvar_paleta(nome, idx, cores):
    """idx: matriz uint8 de índices (0 = transparente); cores: lista de hex para os índices 1..n"""
    im = Image.fromarray(idx.astype(np.uint8), 'P')
    pal = [0, 0, 0] + [c for h in cores for c in hex2rgb(h)]
    im.putpalette(pal + [0] * (768 - len(pal)))
    im.info['transparency'] = 0
    im.save(os.path.join(CAM, nome + '.png'), optimize=True, transparency=0)
    log(nome, f'{os.path.getsize(os.path.join(CAM, nome + ".png")) / 1024:.0f} KB')


def rampa(cores, n=250):
    rgb = np.array([hex2rgb(c) for c in cores], float); t = np.linspace(0, 1, n); s = t * (len(cores) - 1)
    i = np.minimum(len(cores) - 2, np.floor(s).astype(int)); f = (s - i)[:, None]
    return ['#%02x%02x%02x' % tuple(v) for v in np.round(rgb[i] * (1 - f) + rgb[i + 1] * f).astype(int)]


# ---------------- números (os mesmos dos visualizadores) ----------------
DL = dados_visualizador(os.path.join(A2, 'lulc-3d-bhsl', 'docs', 'index.html'))
DF = dados_visualizador(os.path.join(A6, 'fragconn-3d-bhsl', 'docs', 'index.html'))
DI = dados_visualizador(os.path.join(A3, 'icea-canopy-3d-bhsl', 'docs', 'index.html'))
NL, NF, NI = DL['numeros'], DF['numeros'], DI['numeros']
CLASSES = DL['classes']                      # [código, nome, cor, nativa]
ANOS = DL['meta']['anos']

# Artigo 6: tabelas de resultados
R6 = os.path.join(A6, 'resultados')
txt6 = json.load(open(os.path.join(R6, 'numeros_texto.json'), encoding='utf-8'))
par6 = json.load(open(os.path.join(R6, 'parametros.json'), encoding='utf-8'))
morf = pd.read_csv(os.path.join(R6, 'A02_morfologia_2014_2024.csv'))
eca = pd.read_csv(os.path.join(R6, 'B01_eca_anual.csv'))
eca = eca[(eca.habitat == 'NAT')]
perda = pd.read_csv(os.path.join(R6, 'E01_taxas_perda.csv'))
top = pd.read_csv(os.path.join(R6, 'C03_top_conectores.csv'))
met = pd.read_csv(os.path.join(R6, 'A01_metricas_anuais.csv')); met = met[met.habitat == 'NAT'].set_index('year')

# Artigo 3: tabela "Valores" do resumo_numeros.md
res3 = {}
for ln in open(os.path.join(A3, 'resultados', 'resumo_numeros.md'), encoding='utf-8'):
    m = re.match(r'^\| (.+?) \| ([-\d.,]+) \| (.+?) \|$', ln.strip())
    if m: res3[m.group(1)] = float(m.group(2).replace('.', '').replace(',', '.'))
P3 = {'lang': 'LANG (ETH 2020, 10 m)', 'gedi': 'GEDI (Potapov 2019, 30 m)', 'meta': 'META (Meta/WRI, 1 m)'}
P3S = {'lang': 'LANG', 'gedi': 'GEDI', 'meta': 'META'}
icea = {}
for k, nome in P3.items():
    mn = nome + (' – máx.' if k == 'meta' else '')
    icea[k] = {
        'vies': res3[f'{mn} – vies'], 'mae': res3[f'{mn} – mae'], 'rmse': res3[f'{mn} – rmse'], 'r': res3[f'{mn} – r_pearson'],
        'kappa': res3[f'{mn} – kappa dossel ≥ 5 m'], 'f1': res3[f'{mn} – F1 dossel ≥ 5 m'],
        'ccc_alt': res3[f'{mn} – CCC altura'],
        'herb': res3[f'{P3S[k]} – Herbáceo < 2 m (ha)'], 'arbu': res3[f'{P3S[k]} – Arbustivo 2–13 m (ha)'], 'arbo': res3[f'{P3S[k]} – Arbóreo > 13 m (ha)'],
        'icea_medio': NI['icea_medio'][k], 'rmse_icea': NI['rmse_icea'][k], 'ccc_icea': NI['ccc_icea'][k],
    }
n_pegadas = 4986   # amostra comum (T05, completa = 1): conferido abaixo no resumo
for ln in open(os.path.join(A3, 'resultados', 'resumo_numeros.md'), encoding='utf-8'):
    m = re.search(r'amostra comum dos três produtos .*?: (\d+)', ln)
    if m: n_pegadas = int(m.group(1))

area_corr = sum(v[0] for v in NL['serie'].values())
DADOS = {
    'cantos': CANTOS, 'centro': [(bl[0] + bl[2]) / 2, (bl[1] + bl[3]) / 2], 'anos': ANOS,
    'lulc': {
        'classes': [c for c in CLASSES if c[0] not in (7, 31)], 'grupos': DL['grupos'],
        'nativa_ano': NL['nativa_ano'], 'serie': NL['serie'], 'sup_ano': NL['sup_ano'], 'reg_ano': NL['reg_ano'],
        'sup_total': NL['sup_total'], 'reg_total': NL['reg_total'], 'destino': NL['destino'], 'municipios': NL['municipios'],
        'compartimento': NL['compartimento'], 'area_corredor': area_corr,
    },
    'frag': {
        'habitat': NF['habitat'], 'serie': NF['serie'], 'nucleo_pct': NF['nucleo_pct'], 'nos': NF['nos'], 'eca1500': NF['eca1500'],
        'eca_var_pct': NF['eca_var_pct'], 'perda_bruta_ha': NF['perda_bruta_ha'], 'savana_pct_perda': NF['savana_pct_perda'],
        'perda_borda': NF['perda_borda'], 'processos': NF['processos'], 'celulas': NF['celulas'],
        'perda_tamanho': [[r.classe, round(r.loss_rate_pct, 2)] for r in perda[perda.variavel == 'size_c'].itertuples()],
        'perda_fisio': [[r.classe, round(r.loss_rate_pct, 2), round(r.lost_ha, 1)] for r in perda[perda.variavel == 'phys'].itertuples()],
        'morf': {str(y): {r.classe: r.area_ha for r in morf[morf.year == y].itertuples()} for y in (2014, 2024)},
        'eca_pct': {str(d): [round(v, 2) for v in eca[eca.dist_m == d].sort_values('year').ECA_pct_hab] for d in sorted(eca.dist_m.unique())},
        'np': {str(y): int(met.loc[y, 'NP']) for y in (2014, 2024)}, 'meff': {str(y): round(met.loc[y, 'meff_ha'], 1) for y in (2014, 2024)},
        'conectores': [[r.rotulo, r.area_ha, round(r.dPC, 2), round(r.dPCconnector, 2)] for r in top.itertuples()],
        'mediana_razao': round(txt6['mediana_razao_dmeff_dhab_celulas_perda'], 2), 'celulas_perda': txt6['celulas_com_perda'],
        'celulas_meff_cai': txt6['celulas_perda_meff_cai_mais_que_habitat'], 'perda_ate90_pct': round(txt6['perda_ate90m_pct_do_total'], 1),
        'habitat_ate90_pct': round(txt6['habitat_ate90m_pct_2014'], 1), 'corredor_ha': par6['corridor_ha'], 'min_no_ha': par6['min_node_ha'],
        'savana': [txt6['savana_2014_ha'], txt6['savana_2024_ha'], round(txt6['savana_var_pct'], 1)],
        'floresta': [txt6['floresta_2014_ha'], txt6['floresta_2024_ha'], round(txt6['floresta_var_pct'], 1)],
    },
    'icea': {'produtos': icea, 'n_pegadas': n_pegadas, 'h_ref': 15},
}

# ---------------- camadas ----------------
idx_cls = {c[0]: i + 1 for i, c in enumerate(CLASSES)}
lut = np.zeros(256, np.uint8)
for cod, i in idx_cls.items(): lut[cod] = i
for b, ano in enumerate(ANOS, start=1):
    a = para_grade(STACK, banda=b, nodata=0)
    salvar_paleta(f'lulc_{ano}', lut[a], [c[2] for c in CLASSES])

dyn = para_grade(os.path.join(A2, 'RSL', 'GEE_exports', 'BHSL_dinamica_2014_2024.tif'), nodata=0)
salvar_paleta('lulc_dinamica', dyn, ['#2f8f57', '#d9cfa3', '#d7191c', '#4fb3e8', '#2532e4'])

for y in (2014, 2024):
    m = para_grade(os.path.join(R6, f'R1_morphology_{y}.tif'), nodata=255)
    m[m == 255] = 0
    salvar_paleta(f'morf_{y}', m, ['#2f9a6a', '#c9d66b', '#f39a3b'])
cv = para_grade(os.path.join(R6, 'R2_converted_2014_2024.tif'), nodata=255); cv[cv == 255] = 0
salvar_paleta('conversao', cv, ['#e0584f', '#5cc8d8'])
pr = para_grade(os.path.join(R6, 'R4_spatial_process_5km.tif'), nodata=0)
PROC = [('agregação', '#2f9a6a'), ('atrição', '#e2c84f'), ('criação', '#8cc35a'), ('dissecação', '#f39a3b'), ('ampliação', '#5cc8d8'),
        ('fragmentação', '#e0584f'), ('perfuração', '#c06c84'), ('encolhimento', '#b98b4e'), ('estável', '#9fb3aa')]
salvar_paleta('processos', pr, [c for _, c in PROC])
RAMPA = ['#123a3f', '#1f6b5c', '#2f9a6a', '#8cc35a', '#e2c84f', '#f39a3b']
dpc = para_grade(os.path.join(R6, 'R3_patch_importance_dPC_2024_1500m.tif'), resamp=Resampling.nearest, nodata=-1.0, dtype='float32')
t = np.where(dpc > 0, np.clip((np.log10(np.maximum(dpc, 1e-9)) + 4) / 6, 0, 1), np.nan)   # mesma escala do visualizador (10^-4 a 10^2 %)
salvar_paleta('dpc', np.where(np.isnan(t), 0, 1 + np.round(np.nan_to_num(t) * 249)).astype(np.uint8), rampa(RAMPA))

I01 = os.path.join(A3, 'dados_GEE', 'CESL_I01_icea_fc_hd_lang_gedi_meta_30m.tif')
for b, k in ((1, 'lang'), (2, 'gedi'), (3, 'meta')):
    a = para_grade(I01, banda=b, resamp=Resampling.average, nodata=65535, dtype='uint16')
    ok = a != 65535
    salvar_paleta(f'icea_{k}', np.where(ok, 1 + np.round(np.clip(a / 1000, 0, 1) * 249), 0).astype(np.uint8), rampa(RAMPA))

# limite do corredor
lim = gpd.read_file(os.path.join(A3, 'dados_GEE', 'CESL_V01_limite_corredor.shp')).to_crs(4326)
lim['geometry'] = lim.geometry.simplify(0.0008, preserve_topology=True)
lim[['geometry']].to_file(os.path.join(DOCS, 'corredor.geojson'), driver='GeoJSON', COORDINATE_PRECISION=5)
log('corredor.geojson', f'{os.path.getsize(os.path.join(DOCS, "corredor.geojson")) / 1024:.0f} KB')

DADOS['proc'] = PROC
DADOS['rampa'] = RAMPA


# janelas de detalhe dos visualizadores: centro em lon/lat pela mesma malha de controle usada no navegador
def cel2ll(meta, c, l):
    n, ll = meta['ctrl']['n'], meta['ctrl']['ll']
    u = min(max(c / meta['W'] * (n - 1), 0), n - 1.000001); v = min(max(l / meta['H'] * (n - 1), 0), n - 1.000001)
    i, j = int(u), int(v); fu, fv = u - i, v - j; P = lambda jj, ii: ll[jj * n + ii]
    a, b, c2, d = P(j, i), P(j, i + 1), P(j + 1, i), P(j + 1, i + 1)
    return [(a[q] * (1 - fu) + b[q] * fu) * (1 - fv) + (c2[q] * (1 - fu) + d[q] * fu) * fv for q in (0, 1)]


def focos(D):
    out = []
    for jd in D.get('janelas', []):
        if 'lon' in jd and 'lat' in jd:
            out.append({'nome': jd.get('nome', ''), 'll': [jd['lon'], jd['lat']]})
        elif 'c0' in jd and 'meta' in D and 'ctrl' in D['meta']:
            out.append({'nome': jd.get('nome', ''), 'll': cel2ll(D['meta'], jd['c0'] + jd['n'] / 2, jd['r0'] + jd['n'] / 2)})
        elif 'centro_ll' in jd:
            out.append({'nome': jd.get('nome', ''), 'll': jd['centro_ll']})
    return out


DADOS['focos'] = {'lulc': focos(DL), 'frag': focos(DF), 'icea': focos(DI)}
log('focos', {k: len(v) for k, v in DADOS['focos'].items()})

# referências: só as já verificadas (Artigo 6: referencias_verificadas.csv; Artigo 3: lista autorizada do CLAUDE.md)
ref6 = pd.read_csv(os.path.join(A6, 'RSL', 'referencias_verificadas.csv'), encoding='utf-8-sig')
ref6 = {r.chave: (r.nature, r.doi) for r in ref6.itertuples() if r.status == 'ok'}
REF = {k: ref6[k] for k in ('souza2020', 'strassburg2017', 'haddad2015', 'fahrig2003', 'saura2007', 'saura2011eca', 'pascualhortal2006',
                            'bogaert2004', 'jaeger2000', 'soille2009', 'vogt2017', 'taylor1993', 'alvares2013')}
REF.update({
    'lang2023': ('Lang, N., Jetz, W., Schindler, K. & Wegner, J. D. A high-resolution canopy height model of the Earth. *Nat. Ecol. Evol.* **7**, 1778–1789 (2023). https://doi.org/10.1038/s41559-023-02206-6', '10.1038/s41559-023-02206-6'),
    'potapov2021': ('Potapov, P. et al. Mapping global forest canopy height through integration of GEDI and Landsat data. *Remote Sens. Environ.* **253**, 112165 (2021). https://doi.org/10.1016/j.rse.2020.112165', '10.1016/j.rse.2020.112165'),
    'tolan2024': ('Tolan, J. et al. Very high resolution canopy height maps from RGB imagery using self-supervised vision transformer and convolutional decoder trained on aerial lidar. *Remote Sens. Environ.* **300**, 113888 (2024). https://doi.org/10.1016/j.rse.2023.113888', '10.1016/j.rse.2023.113888'),
    'dubayah2020': ("Dubayah, R. et al. The Global Ecosystem Dynamics Investigation: high-resolution laser ranging of the Earth's forests and topography. *Sci. Remote Sens.* **1**, 100002 (2020). https://doi.org/10.1016/j.srs.2020.100002", '10.1016/j.srs.2020.100002'),
    'lin1989': ('Lin, L. I.-K. A concordance correlation coefficient to evaluate reproducibility. *Biometrics* **45**, 255–268 (1989). https://doi.org/10.2307/2532051', '10.2307/2532051'),
    'moudry2024': ('Moudrý, V. et al. Comparison of three global canopy height maps and their applicability to biodiversity modeling: accuracy issues revealed. *Ecosphere* **15**, e70026 (2024). https://doi.org/10.1002/ecs2.70026', '10.1002/ecs2.70026'),
    'gorelick2017': ('Gorelick, N. et al. Google Earth Engine: planetary-scale geospatial analysis for everyone. *Remote Sens. Environ.* **202**, 18–27 (2017). https://doi.org/10.1016/j.rse.2017.06.031', '10.1016/j.rse.2017.06.031'),
    'ribeiro2008': ('Ribeiro, J. F. & Walter, B. M. T. As principais fitofisionomias do bioma Cerrado. In: Sano, S. M., Almeida, S. P. & Ribeiro, J. F. (org.) *Cerrado: ecologia e flora*, v. 1, 151–212 (Embrapa Cerrados, 2008).', ''),
    'aranha2026zenodo': ('Aranha, D. A. Connectivity of natural vegetation in a Cerrado–Pantanal ecological corridor declined nearly twice as fast as habitat area: data and code. *Zenodo* (2026). https://doi.org/10.5281/zenodo.24137643', '10.5281/zenodo.24137643'),
})
DADOS['refs'] = {k: {'txt': v[0], 'doi': v[1] if isinstance(v[1], str) else ''} for k, v in REF.items()}
modelo = open(os.path.join(AQUI, 'web', 'apresentacao.template.html'), encoding='utf-8').read()
html = modelo.replace('/*__DADOS__*/null', json.dumps(DADOS, ensure_ascii=False, separators=(',', ':')))
open(os.path.join(DOCS, 'index.html'), 'w', encoding='utf-8').write(html)
log('docs/index.html', f'{len(html) / 1024:.0f} KB')

# versão de arquivo único, para abrir com duplo clique
import sys; sys.path.insert(0, os.path.join(AQUI, 'scripts'))
from empacotar_offline import empacotar
empacotar()
