"""Mapa de Cobertura Vegetal (COVE) do Corredor Ecológico da Bacia do Rio São Lourenço, MT.

Produto cartográfico do protocolo PROTOCOLO_5V_Mapa_Cobertura_Vegetal.md (Parsifal-PRISMA 5V).
Layout de prancha técnica (A3 paisagem): mapa com tabela de superfícies por classe, localização,
convenções, fonte, escala exata, designação/lâmina, título, elaboração e data.

Uso:   python -I mapa_cobertura_vegetal.py                 (MapBiomas Col. 11, Landsat 30 m, 2014 e 2025)
       python -I mapa_cobertura_vegetal.py --fonte s10     (MapBiomas 10 m Col. 4, Sentinel-2, 2017 e 2025)
       opcionais: --t0 <tif ano inicial> --t1 <tif ano final> --csv <áreas do GEE> --saida <pasta>
Saídas (./saidas), com sufixo _10m na fonte s10:
  COVE_Corredor_BHSL_2025.png (400 dpi) e .pdf
  COVE_Superficies_<ano0>_2025.csv     tabela do mapa (ha, %, variação)
  Relatorio_Gates_V2_V5.md             checagens automáticas dos gates (cobertura, concordância, consistência)
"""
from pathlib import Path
import math
import sys

import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.colors import ListedColormap
from matplotlib.patches import Rectangle

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
D25 = RAIZ / "Mapa Uso do Solo Corredor 2025" / "dados"
D10 = AQUI / "dados_10m"
FONTES = {
    "c11": dict(t0=RAIZ / "Artigo 2 - Desmatamento BHSL 2014-2024" / "RSL" / "GEE_exports" / "BHSL_MB11_2014.tif",
                t1=D25 / "CESL_MB11_2025.tif", csv=D25 / "CESL_MB11_2025_areas.csv", ano0=2014, ano=2025, suf="",
                colecao="Projeto MapBiomas, Coleção 11", sensor="Landsat 30 m", umm="0,09", lamina="COVE",
                res_txt="Landsat 30 m"),
    "s10": dict(t0=D10 / "CESL_MB10m_C4_2017.tif", t1=D10 / "CESL_MB10m_C4_2025.tif",
                csv=D10 / "CESL_MB10m_C4_areas.csv", ano0=2017, ano=2025, suf="_10m",
                colecao="MapBiomas 10 m, Coleção 4", sensor="Sentinel-2 10 m", umm="0,01", lamina="COVE-10",
                res_txt="Sentinel-2 10 m"),
}
args = sys.argv[1:]
def opt(nome, padrao=None):
    return args[args.index(nome) + 1] if nome in args else padrao
CFG = FONTES[opt("--fonte", "c11")]
TIF1 = Path(opt("--t1", CFG["t1"])); TIF0 = Path(opt("--t0", CFG["t0"]))
CSV_GEE = Path(opt("--csv", CFG["csv"]))
SUF = CFG["suf"]
CORR = D25 / "CESL_V01_limite_corredor.shp"
MUN = D25 / "BHSL_municipios.geojson"
UF = RAIZ / "Artigo 6 - Fragmentacao Conectividade Corredor BHSL" / "dados_ibge" / "br_uf.json"
OUT = Path(opt("--saida", AQUI / "saidas"))
OUT.mkdir(parents=True, exist_ok=True)

ANO, ANO0 = CFG["ano"], CFG["ano0"]

# ------------------------------------------------------------------ legenda (V1, congelada)
# chave, descrição no mapa, cor, grupo, códigos MapBiomas Col. 11
LEG = [
    ("flo", "Formação Florestal", "#1b7a3e", "nat", [3, 5, 6, 49]),
    ("sav", "Formação Savânica", "#6cc26a", "nat", [4]),
    ("cam", "Formação Campestre", "#d9b44a", "nat", [12, 13, 50]),
    ("ala", "Campo Alagado e Área Pantanosa", "#3f9aa3", "nat", [11]),
    ("afl", "Afloramento Rochoso", "#e98a4c", "nat", [29]),
    ("pas", "Pastagem", "#ece9e0", "out", [15]),
    ("mos", "Mosaico de Usos", "#dcd7cb", "out", [21]),
    ("agr", "Agricultura", "#d2cad9", "out", [19, 39, 41, 62, 20, 40, 46, 47, 48, 35, 36]),
    ("sil", "Silvicultura", "#b5a98a", "out", [9]),
    ("urb", "Área Urbanizada", "#8c8c8c", "out", [24]),
    ("nve", "Outras Áreas não Vegetadas", "#b4b4b4", "out", [25, 30, 23, 32]),
    ("agu", "Rios, Lagos e Aquicultura", "#2f74c0", "out", [33, 31]),
    ("ncl", "Não Classificada (código 7)", "#f4f4f4", "out", [7]),
]
COD2K = {c: k for k, *_, cods in LEG for c in cods}
INFO = {k: (d, cor, g) for k, d, cor, g, _ in LEG}
NATIVA_SUPR = {3, 4, 5, 6, 49, 11, 12, 13, 50}   # vegetação que pode ser suprimida (sem afloramento)
ANTROP = {15, 21, 19, 39, 41, 62, 20, 40, 46, 47, 48, 35, 36, 9, 24, 25, 30, 23}
COR_SUPR = "#d7191c"

NOMES = {"rondonopolis": "Rondonópolis", "poxoreo": "Poxoréu", "poxoreu": "Poxoréu",
         "sao jose do povo": "São José do Povo", "santo antonio do leverger": "Santo Antônio do Leverger",
         "pedra preta": "Pedra Preta", "guiratinga": "Guiratinga", "juscimeira": "Juscimeira",
         "jaciara": "Jaciara", "dom aquino": "Dom Aquino", "tesouro": "Tesouro",
         "sao pedro da cipa": "São Pedro da Cipa", "campo verde": "Campo Verde",
         "primavera do leste": "Primavera do Leste", "alto garcas": "Alto Garças",
         "itiquira": "Itiquira", "barao de melgaco": "Barão de Melgaço", "cuiaba": "Cuiabá"}

plt.rcParams.update({"font.family": "Arial", "font.size": 8, "axes.linewidth": 0.6,
                     "pdf.fonttype": 42, "lines.dashed_pattern": [5, 2.5]})
HALO = [pe.withStroke(linewidth=2.4, foreground="white")]
def br(v, n=0): return f"{v:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")

# ------------------------------------------------------------------ dados
corr = gpd.read_file(CORR)
mun = gpd.read_file(MUN)
with rasterio.open(TIF1) as r:
    a1 = r.read(1); tr, crs, b = r.transform, r.crs, r.bounds
    px_ha = abs(tr.a * tr.e) / 1e4
    RES = abs(tr.a)
with rasterio.open(TIF0) as r:
    assert r.transform == tr and r.crs == crs and r.shape == a1.shape, f"grades {ANO0}/{ANO} diferentes"
    a0 = r.read(1)
corr = corr.to_crs(crs); mun = mun.to_crs(crs)
dentro = ~geometry_mask(corr.geometry, out_shape=a1.shape, transform=tr)
a1[~dentro] = 0; a0[~dentro] = 0

def areas(a):
    n = np.bincount(a.ravel(), minlength=256)
    c = np.nonzero(n)[0]; c = c[c > 0]
    s = pd.Series(n[c] * px_ha, index=c.astype(int))
    fora = [int(x) for x in s.index if x not in COD2K]
    if fora:
        print("AVISO: códigos fora da legenda:", fora)
    return s, s.groupby(lambda x: COD2K.get(x, "ncl")).sum()

cls1, k1 = areas(a1)
cls0, k0 = areas(a0)
L_NAT = np.zeros(256, bool); L_NAT[list(NATIVA_SUPR)] = True
L_ANT = np.zeros(256, bool); L_ANT[list(ANTROP)] = True
supr = L_NAT[a0] & L_ANT[a1]                      # fora do corredor os códigos são 0
regen_ha = (L_ANT[a0] & L_NAT[a1]).sum() * px_ha
supr_ha = supr.sum() * px_ha

tab = pd.DataFrame([{"chave": k, "classe": d, "grupo": "Cobertura vegetal nativa" if g == "nat" else "Outras áreas",
                     "codigos_MapBiomas": "+".join(map(str, cods)),
                     f"area_{ANO0}_ha": k0.get(k, 0.0), f"area_{ANO}_ha": k1.get(k, 0.0)}
                    for k, d, _, g, cods in LEG])
tab = tab[(tab[f"area_{ANO}_ha"] > 0) | (tab[f"area_{ANO0}_ha"] > 0)].reset_index(drop=True)
TOT = tab[f"area_{ANO}_ha"].sum()
tab[f"pct_{ANO}"] = 100 * tab[f"area_{ANO}_ha"] / TOT
tab["variacao_ha"] = tab[f"area_{ANO}_ha"] - tab[f"area_{ANO0}_ha"]
tab["variacao_pct"] = 100 * tab.variacao_ha / tab[f"area_{ANO0}_ha"].replace(0, np.nan)
nat = tab[tab.grupo == "Cobertura vegetal nativa"]
NAT1, NAT0 = nat[f"area_{ANO}_ha"].sum(), nat[f"area_{ANO0}_ha"].sum()
class _F:
    def __init__(s, f): s.f = f
    def write(s, t): s.f.write(t if t.count(";") > 3 and "," in t and "." not in t else t.replace(".", ","))
with open(OUT / f"COVE_Superficies_{ANO0}_{ANO}{SUF}.csv", "w", encoding="utf-8-sig", newline="") as f0:
    f = _F(f0)
    tab.drop(columns="chave").round(2).to_csv(f, index=False, sep=";", decimal=",")
    f.write(f"\nSubtotal vegetação nativa;;;{NAT0:.2f};{NAT1:.2f};{100*NAT1/TOT:.2f};{NAT1-NAT0:.2f};{100*(NAT1-NAT0)/NAT0:.2f}\n")
    f.write(f"Total corredor;;;{tab[f'area_{ANO0}_ha'].sum():.2f};{TOT:.2f};100;;\n")
    f.write(f"Supressão bruta {ANO0}-{ANO} (nativa -> uso antrópico);;;;{supr_ha:.2f};;;\n")
    f.write(f"Regeneração bruta {ANO0}-{ANO} (uso antrópico -> nativa);;;;{regen_ha:.2f};;;\n".replace(".", ","))
print(tab.round(1).to_string(index=False))
print(f"Nativa {ANO0}: {NAT0:.1f} ha | {ANO}: {NAT1:.1f} ha | supressão {supr_ha:.1f} | regeneração {regen_ha:.1f}")

# ------------------------------------------------------------------ figura A3
W, H = 42.0 / 2.54, 29.7 / 2.54
fig = plt.figure(figsize=(W, H))
fig.add_artist(Rectangle((0.008, 0.011), 0.984, 0.978, transform=fig.transFigure, fill=False, lw=1.2, ec="black"))

MAP = [0.040, 0.050, 0.700, 0.915]                     # fração da figura
ax = fig.add_axes(MAP)
w_m, h_m = MAP[2] * W * 0.0254, MAP[3] * H * 0.0254   # tamanho físico do quadro (m)
cx0, cx1, cy0, cy1 = corr.total_bounds[0], corr.total_bounds[2], corr.total_bounds[1], corr.total_bounds[3]
ESC = int(math.ceil(max((cx1 - cx0) * 1.03 / w_m, (cy1 - cy0) * 1.05 / h_m) / 50_000) * 50_000)
gw, gh = ESC * w_m, ESC * h_m
x1 = cx1 + 0.012 * gw; x0 = x1 - gw                    # corredor encostado à direita: tabela no vazio a SW
ym = (cy0 + cy1) / 2; y0, y1 = ym - gh / 2, ym + gh / 2

keys = [k for k, *_ in LEG]
lut = np.zeros(256, dtype=np.uint8)
for c, k in COD2K.items():
    lut[c] = keys.index(k) + 1
cores = ["#ffffff"] + [INFO[k][1] for k in keys] + [COR_SUPR]
K = max(1, int(round(20 / RES)))                 # 30 m -> 1; 10 m -> 2
img = lut[a1[::K, ::K]]
img[supr[::K, ::K]] = len(cores) - 1
img = np.ma.masked_equal(img, 0)
ext = (b.left, b.left + img.shape[1] * K * RES, b.top - img.shape[0] * K * RES, b.top)
ax.set_facecolor("#ffffff")
ax.imshow(img, cmap=ListedColormap(cores), vmin=0, vmax=len(cores) - 1, extent=ext,
          interpolation="none", zorder=1)
mun.boundary.plot(ax=ax, color="#5a5a5a", lw=0.45, ls="--", zorder=2)
corr.boundary.plot(ax=ax, color="#ff7f00", lw=3.2, zorder=3, alpha=0.9)
corr.boundary.plot(ax=ax, color="#7a2e00", lw=0.6, ls="--", zorder=3.1)
cg = corr.union_all()
for _, m in mun.iterrows():
    parte = m.geometry.intersection(cg)
    if parte.is_empty or parte.area < 2e8:
        continue
    p = parte.representative_point()
    nome = NOMES.get(str(m.ADM2_NAME).lower(), str(m.ADM2_NAME).title().replace(" Do ", " do ").replace(" De ", " de "))
    ax.text(p.x, p.y, nome, fontsize=8, ha="center", va="center", style="italic", fontweight="bold",
            color="#1a1a1a", path_effects=HALO, zorder=5)
ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect("equal", adjustable="box")

passo = 20_000
xs = np.arange(math.ceil(x0 / passo) * passo, x1, passo)
ys = np.arange(math.ceil(y0 / passo) * passo, y1, passo)
for spine in ax.spines.values():
    spine.set_linewidth(1.0)
ax.set_xticks(xs); ax.set_yticks(ys)
ax.tick_params(top=True, right=True, labeltop=True, labelright=True, length=4, width=0.6, direction="out")
ax.set_xticklabels([f"{v:.0f}" for v in xs], fontsize=7)
ax.set_yticklabels([f"{v:.0f}" for v in ys], fontsize=7, rotation=90, va="center")
for lab in ax.get_yticklabels(which="both"):
    lab.set_rotation(90)
ax.set_xlabel(""); ax.set_ylabel("")
ax.grid(color="#9aa3ad", lw=0.35, ls="-", alpha=0.6, zorder=0)
ax.set_axisbelow(False)

# norte
nx, ny = 0.035, 0.955
ax.annotate("", xy=(nx, ny), xytext=(nx, ny - 0.075), xycoords="axes fraction",
            arrowprops=dict(facecolor="black", edgecolor="black", width=1.2, headwidth=9, headlength=11), zorder=8)
ax.text(nx, ny + 0.006, "N", transform=ax.transAxes, ha="center", va="bottom", fontsize=13, fontweight="bold", zorder=8)

# ------------------------------------------------------------------ tabela de superfícies no mapa (estilo COVE)
rows = [("sec", "Cobertura vegetal nativa")]
rows += [("cls", r) for _, r in tab[tab.grupo == "Cobertura vegetal nativa"].iterrows()]
rows += [("sub", "Subtotal vegetação nativa")]
rows += [("sec", "Outras áreas")]
rows += [("cls", r) for _, r in tab[tab.grupo == "Outras áreas"].iterrows()]
rows += [("tot", "Total")]
RH = 0.0121                                             # altura da linha (fração da figura)
TW = 0.268
TH = RH * (len(rows) + 3)
tx, ty = MAP[0] + 0.006, MAP[1] + 0.010
tx_ = fig.add_axes([tx, ty, TW, TH]); tx_.set_xlim(0, 1); tx_.set_ylim(-1, len(rows) + 2)
tx_.set_xticks([]); tx_.set_yticks([])
tx_.set_facecolor("white")
for s in tx_.spines.values():
    s.set_linewidth(0.8)
C = [0.0, 0.43, 0.53, 0.72, 0.82, 1.0]                  # descrição | cor | ha | % | variação
def cell_lines(yy):
    for c in C[1:-1]:
        tx_.plot([c, c], [yy, yy + 1], color="#555555", lw=0.4)
N = len(rows) + 2
# cabeçalho em 2 linhas
tx_.add_patch(Rectangle((0, N - 2), 1, 2, fc="#d9d9d9", ec="none"))
tx_.text((C[0] + C[1]) / 2, N - 1, "Descrição", ha="center", va="center", fontsize=6.8, fontweight="bold")
tx_.text((C[1] + C[2]) / 2, N - 1, "Cor", ha="center", va="center", fontsize=6.8, fontweight="bold")
tx_.text((C[2] + C[4]) / 2, N - 0.5, f"Superfície {ANO}", ha="center", va="center", fontsize=6.8, fontweight="bold")
tx_.text((C[2] + C[3]) / 2, N - 1.5, "ha", ha="center", va="center", fontsize=6.8, fontweight="bold")
tx_.text((C[3] + C[4]) / 2, N - 1.5, "%", ha="center", va="center", fontsize=6.8, fontweight="bold")
tx_.text((C[4] + C[5]) / 2, N - 0.5, f"Var. {ANO0}–{ANO}", ha="center", va="center", fontsize=6.8, fontweight="bold")
tx_.text((C[4] + C[5]) / 2, N - 1.5, "ha", ha="center", va="center", fontsize=6.8, fontweight="bold")
tx_.plot([C[2], C[4]], [N - 1, N - 1], color="#555555", lw=0.4)
tx_.plot([C[4], C[5]], [N - 1, N - 1], color="#555555", lw=0.4)
for c in (C[1], C[2], C[4]):
    tx_.plot([c, c], [N - 2, N], color="#555555", lw=0.4)
tx_.plot([C[3], C[3]], [N - 2, N - 1], color="#555555", lw=0.4)
tx_.plot([0, 1], [N - 2, N - 2], color="black", lw=0.8)
yy = N - 3
for tipo, r in rows:
    if tipo == "sec":
        tx_.add_patch(Rectangle((0, yy), 1, 1, fc="#f0f0f0", ec="none"))
        tx_.text(0.5, yy + 0.5, r, ha="center", va="center", fontsize=6.6, style="italic", fontweight="bold")
    elif tipo == "cls":
        k = r.chave
        tx_.text(0.012, yy + 0.5, r.classe, va="center", fontsize=6.5)
        tx_.add_patch(Rectangle((C[1] + 0.012, yy + 0.14), C[2] - C[1] - 0.024, 0.72, fc=INFO[k][1], ec="#444444", lw=0.4))
        tx_.text(C[3] - 0.01, yy + 0.5, br(r[f"area_{ANO}_ha"], 2), ha="right", va="center", fontsize=6.5)
        tx_.text(C[4] - 0.01, yy + 0.5, br(r[f"pct_{ANO}"], 2), ha="right", va="center", fontsize=6.5)
        v = r.variacao_ha
        tx_.text(C[5] - 0.01, yy + 0.5, ("+" if v > 0 else "") + br(v, 0), ha="right", va="center", fontsize=6.5,
                 color="#b2182b" if (v < 0 and r.grupo.startswith("Cobertura")) else "#222222")
        cell_lines(yy)
    else:
        a, pc, v = (NAT1, 100 * NAT1 / TOT, NAT1 - NAT0) if tipo == "sub" else (TOT, 100.0, None)
        tx_.add_patch(Rectangle((0, yy), 1, 1, fc="#e6efe6" if tipo == "sub" else "#d9d9d9", ec="none"))
        tx_.text(C[2] - 0.012, yy + 0.5, r + ":", ha="right", va="center", fontsize=6.6, fontweight="bold")
        tx_.text(C[3] - 0.01, yy + 0.5, br(a, 2), ha="right", va="center", fontsize=6.6, fontweight="bold")
        tx_.text(C[4] - 0.01, yy + 0.5, br(pc, 2), ha="right", va="center", fontsize=6.6, fontweight="bold")
        if v is not None:
            tx_.text(C[5] - 0.01, yy + 0.5, br(v, 0), ha="right", va="center", fontsize=6.6, fontweight="bold", color="#b2182b")
        for c in (C[2], C[3], C[4]):
            tx_.plot([c, c], [yy, yy + 1], color="#555555", lw=0.4)
    tx_.plot([0, 1], [yy, yy], color="#555555", lw=0.3)
    yy -= 1
# rodapé da tabela: supressão
tx_.add_patch(Rectangle((0.012, yy + 0.18), 0.05, 0.64, fc=COR_SUPR, ec="#444444", lw=0.4))
tx_.text(0.075, yy + 0.5, f"Supressão bruta de vegetação nativa {ANO0}–{ANO}: {br(supr_ha)} ha   ·   regeneração: {br(regen_ha)} ha",
         va="center", fontsize=6.3)

# escala gráfica no mapa (canto inferior direito)
sx, sy, km, n = x1 - 0.30 * gw, y0 + 0.030 * gh, 40, 4
seg = km * 1000 / n
for i in range(n):
    ax.add_patch(Rectangle((sx + i * seg, sy), seg, 0.006 * gh, fc="black" if i % 2 == 0 else "white", ec="black", lw=0.6, zorder=9))
for i in range(n + 1):
    ax.text(sx + i * seg, sy + 0.010 * gh, f"{km * i / n:g}", ha="center", va="bottom", fontsize=7.5, zorder=9, path_effects=HALO)
ax.text(sx + km * 1000 + 1500, sy + 0.003 * gh, "km", ha="left", va="center", fontsize=7.5, zorder=9, path_effects=HALO)

# ------------------------------------------------------------------ coluna direita (carimbo)
RX, RW = 0.758, 0.226
def caixa(y_top, y_bot, titulo=None):
    a = fig.add_axes([RX, y_bot, RW, y_top - y_bot]); a.set_xlim(0, 1); a.set_ylim(0, 1)
    a.set_xticks([]); a.set_yticks([])
    for s in a.spines.values():
        s.set_linewidth(0.9)
    if titulo:
        a.text(0.03, 0.93 if (y_top - y_bot) > 0.12 else 0.84, titulo, fontsize=7.5, fontweight="bold", va="top")
    return a

# 1. localização
loc = caixa(0.985, 0.700)
loc.text(0.5, 0.965, "MAPA DE LOCALIZAÇÃO", ha="center", va="top", fontsize=9.5, fontweight="bold")
loc.text(0.5, 0.905, "Brasil · Mato Grosso · Corredor BHSL", ha="center", va="top", fontsize=7.5)
uf = gpd.read_file(UF).set_crs(4326, allow_override=True)
mt = uf[uf.codarea.astype(str) == "51"]
corr_g = corr.to_crs(4326)
i1 = fig.add_axes([RX + 0.006, 0.712, RW * 0.47, 0.235])
uf.plot(ax=i1, fc="#ebebeb", ec="#8a8a8a", lw=0.3)
mt.plot(ax=i1, fc="#ffe7a8", ec="#7a5a00", lw=0.6)
cb = corr_g.total_bounds
i1.add_patch(Rectangle((cb[0] - 0.6, cb[1] - 0.6), cb[2] - cb[0] + 1.2, cb[3] - cb[1] + 1.2, fc=COR_SUPR, ec=COR_SUPR, lw=0.6))
i1.text(-51.0, -3.0, "BRASIL", fontsize=6.5, ha="center", color="#444444")
i1.text(-41.5, -27.0, "Oceano\nAtlântico", fontsize=5.5, ha="center", style="italic", color="#2f74c0")
i1.set_xlim(-74.5, -34); i1.set_ylim(-34.5, 6); i1.set_aspect("equal")
i1.set_facecolor("#dfeefa"); i1.set_xticks([]); i1.set_yticks([]); i1.set_xlabel(""); i1.set_ylabel("")
i2 = fig.add_axes([RX + RW * 0.52, 0.712, RW * 0.465, 0.235])
uf.plot(ax=i2, fc="#ebebeb", ec="#9a9a9a", lw=0.3)
mt.plot(ax=i2, fc="#ffe7a8", ec="#7a5a00", lw=0.8)
corr_g.plot(ax=i2, fc=COR_SUPR, ec="#7a0000", lw=0.4)
i2.text(-55.8, -11.5, "MATO\nGROSSO", fontsize=6.8, ha="center", fontweight="bold", color="#5a4300")
i2.plot(-56.097, -15.601, marker="*", ms=6, color="black")
i2.text(-56.25, -15.25, "Cuiabá", fontsize=6, ha="right")
mb = mt.total_bounds
i2.set_xlim(mb[0] - 0.4, mb[2] + 0.4); i2.set_ylim(mb[1] - 0.4, mb[3] + 0.4); i2.set_aspect("equal")
i2.set_xticks([]); i2.set_yticks([]); i2.set_facecolor("white"); i2.set_xlabel(""); i2.set_ylabel("")
for a_ in (i1, i2):
    for s in a_.spines.values():
        s.set_linewidth(0.6)

# 2. convenções
cv = caixa(0.700, 0.505)
cv.text(0.5, 0.95, "SIGNOS CONVENCIONAIS", ha="center", va="top", fontsize=9, fontweight="bold")
itens = [
    ("lin_corr", "Limite do Corredor Ecológico (BHSL)"),
    ("lin_mun", "Limite municipal"),
    ("txt", "Município"),
    ("pat_" + COR_SUPR, f"Supressão de vegetação nativa {ANO0}–{ANO}"),
    ("pat_" + INFO["agu"][1], "Rios, lagos e reservatórios"),
    ("grid", "Quadrícula UTM (20 km)"),
]
yy = 0.80
for t, lab in itens:
    if t == "lin_corr":
        cv.plot([0.08, 0.22], [yy, yy], color="#ff7f00", lw=3.2, alpha=0.9)
        cv.plot([0.08, 0.22], [yy, yy], color="#7a2e00", lw=0.6, ls=(0, (4, 2)))
    elif t == "lin_mun":
        cv.plot([0.08, 0.22], [yy, yy], color="#5a5a5a", lw=0.6, ls=(0, (5, 2.5)))
    elif t == "txt":
        cv.text(0.15, yy, "Jaciara", ha="center", va="center", fontsize=7, style="italic", fontweight="bold")
    elif t == "grid":
        cv.plot([0.08, 0.22], [yy, yy], color="#9aa3ad", lw=0.6)
    else:
        cv.add_patch(Rectangle((0.10, yy - 0.045), 0.10, 0.09, fc=t[4:], ec="#444444", lw=0.4))
    cv.text(0.27, yy, lab, va="center", fontsize=7.5)
    yy -= 0.13

# 3. fonte
fo = caixa(0.505, 0.385)
fo.text(0.03, 0.90, "FONTE DOS DADOS:", fontsize=7.5, fontweight="bold", va="top")
fo.text(0.03, 0.72,
        f"Cobertura: {CFG['colecao']}, anos {ANO0} e {ANO},\n"
        f"{CFG['sensor']} (unidade mínima {CFG['umm']} ha), via Google Earth Engine.\n"
        "Limites: Corredor Ecológico BHSL (CESL_V01); municípios e\n"
        "UF: IBGE. Projeção UTM, Datum SIRGAS 2000, Zona 21 Sul\n"
        f"(EPSG:31981), MC 57° W. Áreas na grade UTM de {RES:g} × {RES:g} m."
        + (f"\nExibição reamostrada a {K * RES:g} m (vizinho mais próximo)." if K > 1 else ""),
        fontsize=6.8, va="top", linespacing=1.35)

# 4. escala
es = caixa(0.385, 0.300)
es.text(0.03, 0.88, "ESCALA:", fontsize=7.5, fontweight="bold", va="top")
es.text(0.5, 0.62, f"1:{br(ESC)}", ha="center", va="center", fontsize=11, fontweight="bold")
es.text(0.5, 0.20, "(impressão em A3, 420 × 297 mm)", ha="center", va="center", fontsize=6.5, color="#444444")

# 5. designação / lâmina
dg = caixa(0.300, 0.205)
dg.plot([0.64, 0.64], [0, 1], color="black", lw=0.9)
dg.text(0.03, 0.86, "DESIGNAÇÃO:", fontsize=7, fontweight="bold", va="top")
dg.text(0.32, 0.40, "MAPA DE\nCOBERTURA VEGETAL", ha="center", va="center", fontsize=10, linespacing=1.15)
dg.text(0.67, 0.86, "LÂMINA:", fontsize=7, fontweight="bold", va="top")
dg.text(0.82, 0.40, CFG["lamina"], ha="center", va="center", fontsize=17, fontweight="bold")

# 6. título
tt = caixa(0.205, 0.105)
tt.text(0.03, 0.88, "TÍTULO:", fontsize=7, fontweight="bold", va="top")
tt.text(0.5, 0.42, "Cobertura Vegetal Nativa do\nCorredor Ecológico da Bacia do Rio São Lourenço\n"
        f"Mato Grosso · ano-base {ANO} · {CFG['res_txt']}", ha="center", va="center", fontsize=8.8, linespacing=1.3)

# 7. elaboração e 8. data
el = caixa(0.105, 0.052)
el.text(0.03, 0.84, "ELABORAÇÃO:", fontsize=7, fontweight="bold", va="top")
el.text(0.5, 0.36, "D. A. Aranha · PPGEO/UFR · LASERGEO", ha="center", va="center", fontsize=8.3, fontweight="bold")
dt = caixa(0.052, 0.018)
dt.text(0.03, 0.76, "DATA:", fontsize=6.5, fontweight="bold", va="top")
dt.text(0.62, 0.46, "DEZEMBRO · 2026", ha="center", va="center", fontsize=8.5, fontweight="bold")

for ext_, dpi in (("png", 400), ("pdf", 300)):
    fig.savefig(OUT / f"COVE_Corredor_BHSL_{ANO}{SUF}.{ext_}", dpi=dpi)
print("Escala 1:", ESC, "| salvo em", OUT)

# ------------------------------------------------------------------ relatório de gates (checagens por código)
if CSV_GEE.exists():
    gee = pd.read_csv(CSV_GEE)
    if "ano" in gee.columns:
        gee = gee[gee.ano == ANO]
    gee = gee.groupby("classe")["area_ha"].sum()
else:
    gee = pd.Series(dtype=float)
comp = pd.DataFrame({"raster_ha": cls1, "gee_ha": gee}).dropna()
comp["dif_pct"] = 100 * (comp.raster_ha - comp.gee_ha) / comp.gee_ha
cob1 = 100 * (a1[dentro] > 0).mean(); cob0 = 100 * (a0[dentro] > 0).mean()
area_vet = corr.area.sum() / 1e4
rel = [f"# Relatório automático dos gates · {CFG['lamina']} {ANO}", "",
       f"Gerado por `mapa_cobertura_vegetal.py`. Fonte: {CFG['colecao']} ({CFG['sensor']}); "
       f"grade de {RES:g} m. Escala da prancha: 1:{br(ESC)}.", "",
       "## V2 · Cobertura dos dados",
       f"- Pixels do corredor com classe válida: {cob1:.3f}% ({ANO}) e {cob0:.3f}% ({ANO0}). Meta: ≥ 99,9%.",
       f"- Área vetorial do corredor: {br(area_vet, 1)} ha; área rasterizada: {br(TOT, 1)} ha "
       f"(diferença {100*(TOT-area_vet)/area_vet:+.2f}%, efeito da borda de pixels). Meta: |dif| ≤ 0,5%.",
       f"- Grades {ANO0} e {ANO}: mesma origem, resolução e CRS (verificado por assert).", "",
       "## V3 · Concordância raster local × estatística do GEE (ano " + str(ANO) + ")",
       "| Código | Raster local (ha) | GEE (ha) | Diferença (%) |", "|---:|---:|---:|---:|"]
rel += [f"| {int(i)} | {br(r.raster_ha, 1)} | {br(r.gee_ha, 1)} | {r.dif_pct:+.2f} |" for i, r in comp.iterrows()]
rel += [f"", (f"- Maior diferença absoluta: {comp.dif_pct.abs().max():.2f}%. Meta: ≤ 1% por classe com área > 100 ha."
              if len(comp) else f"- CSV de áreas do GEE não encontrado ({CSV_GEE.name}): V3 pendente."),
        "", "## V3 · Consistência temporal",
        f"- Vegetação nativa (classes do grupo nativo, com afloramento): {br(NAT0, 1)} ha em {ANO0}; {br(NAT1, 1)} ha em {ANO} "
        f"(variação líquida {br(NAT1-NAT0, 1)} ha; {100*(NAT1-NAT0)/NAT0:+.2f}%).",
        f"- Supressão bruta (nativa sem afloramento → uso antrópico): {br(supr_ha, 1)} ha; regeneração bruta: {br(regen_ha, 1)} ha.",
        ("- Conferir contra a série do Artigo 2 (Col. 11, 2014 a 2024) antes de citar números em texto."
         if SUF == "" else "- Fonte de 10 m não é comparável diretamente com a Col. 11 (30 m) dos Artigos 2 e 6: "
         "legenda, sensor e período diferentes. Comparar só as tendências."),
        "", "## V4 · Pendências de qualidade",
        f"- Código 7 presente ({br(k1.get('ncl', 0), 1)} ha em {ANO}): conferir na legenda oficial ({CFG['colecao']}).",
        f"- Acurácia temática para o Cerrado/MT: extrair do ATBD/estatísticas de acurácia de {CFG['colecao']} (NR até lá).",
        "- Sem validação de campo própria; mapa herda os erros de omissão/comissão do MapBiomas.",
        "", "## V5 · Fechamento aritmético",
        f"- Soma das classes = {br(TOT, 2)} ha; soma dos % = {tab[f'pct_{ANO}'].sum():.4f}.",
        ]
(OUT / f"Relatorio_Gates_V2_V5{SUF}.md").write_text("\n".join(rel) + "\n", encoding="utf-8")
print("Relatório dos gates salvo em", OUT / f"Relatorio_Gates_V2_V5{SUF}.md")
