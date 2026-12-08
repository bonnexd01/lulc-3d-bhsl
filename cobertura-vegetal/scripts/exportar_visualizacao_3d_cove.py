"""Exporta o Mapa de Cobertura Vegetal (COVE-10, MapBiomas 10 m Col. 4, 2017 e 2025) para o visualizador 3D.

Mesmo motor (Three.js + MapLibre) do visualizador LULC do Artigo 2, do ICEA (Artigo 3) e do FragConn (Artigo 6),
com a legenda da prancha COVE e uma comparação 30 m (Col. 11) × 10 m nas janelas de detalhe.

Uso:   python -I exportar_visualizacao_3d_cove.py
Saída: Visualizacao_3D/COVE_BHSL_3D.html (arquivo único; abre no navegador com internet, por causa dos mapas-base)
"""
from pathlib import Path
import base64
import json
import math
import zlib

import numpy as np
import geopandas as gpd
import rasterio
from rasterio.features import geometry_mask, rasterize
from pyproj import Geod, Transformer

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
D10 = AQUI / "dados_10m"
D25 = RAIZ / "Mapa Uso do Solo Corredor 2025" / "dados"
T0, T1 = D10 / "CESL_MB10m_C4_2017.tif", D10 / "CESL_MB10m_C4_2025.tif"
T30 = D25 / "CESL_MB11_2025.tif"
CORR, MUN = D25 / "CESL_V01_limite_corredor.shp", D25 / "BHSL_municipios.geojson"
MODELO = AQUI / "Visualizacao_3D" / "visualizador_cove_3d.template.html"
SAIDA = AQUI / "Visualizacao_3D" / "COVE_BHSL_3D.html"

ANOS = [2017, 2025]
BLOCO = 30          # visão geral: 30 x 30 pixels de 10 m = blocos de 300 m (igual ao LULC)
JANELA = 360        # janelas de detalhe: 360 x 360 pixels = 3,6 km

# legenda da prancha COVE: (código representativo, rótulo, cor, nativa, códigos MapBiomas)
LEG = [
    (3, "Formação Florestal", "#1b7a3e", True, [3, 5, 6, 49]),
    (4, "Formação Savânica", "#6cc26a", True, [4]),
    (12, "Formação Campestre", "#d9b44a", True, [12, 13, 50]),
    (11, "Campo Alagado e Área Pantanosa", "#3f9aa3", True, [11]),
    (29, "Afloramento Rochoso", "#e98a4c", True, [29]),
    (15, "Pastagem", "#ece9e0", False, [15]),
    (21, "Mosaico de Usos", "#dcd7cb", False, [21]),
    (39, "Agricultura", "#c9bfd4", False, [19, 39, 41, 62, 20, 40, 46, 47, 48, 35, 36]),
    (9, "Silvicultura", "#b5a98a", False, [9]),
    (24, "Área Urbanizada", "#8c8c8c", False, [24]),
    (25, "Outras Áreas não Vegetadas", "#b4b4b4", False, [25, 30, 23, 32]),
    (33, "Rios, Lagos e Aquicultura", "#2f74c0", False, [33, 31]),
    (7, "Não Classificada", "#f4f4f4", False, [7]),
]
GRUPOS = [("Floresta", [0], "#1b7a3e"), ("Savana", [1], "#6cc26a"), ("Campo, alagado e afloramento", [2, 3, 4], "#c9b25a"),
          ("Pastagem", [5], "#ece9e0"), ("Mosaico de usos", [6], "#dcd7cb"), ("Agricultura", [7], "#c9bfd4"),
          ("Silvicultura", [8], "#b5a98a"), ("Urbano e outros", [9, 10, 12], "#8c8c8c"), ("Água", [11], "#2f74c0")]
NATIVA_SUPR = {3, 4, 5, 6, 49, 11, 12, 13, 50}          # mesma regra da prancha (sem afloramento)
ANTROP = {15, 21, 19, 39, 41, 62, 20, 40, 46, 47, 48, 35, 36, 9, 24, 25, 30, 23}
NOMES = {"Poxoreo": "Poxoréu", "Rondonopolis": "Rondonópolis", "Santo Antonio Do Leverger": "Santo Antônio do Leverger",
         "Sao Jose Do Povo": "São José do Povo", "Sao Pedro Da Cipa": "São Pedro da Cipa", "Dom Aquino": "Dom Aquino"}


def b64z(a):
    return base64.b64encode(zlib.compress(np.ascontiguousarray(a, dtype=np.uint8).tobytes(), 9)).decode("ascii")


def log(*a):
    print(*a, flush=True)


def georref(x0, y0, W, H, pix):
    inv = Transformer.from_crs("EPSG:31981", "EPSG:4326", always_xy=True)
    cx, cy = x0 + W / 2 * pix, y0 - H / 2 * pix
    lon_c, lat_c = inv.transform(cx, cy)
    lon_e, lat_e = inv.transform(cx + 10_000, cy)
    az, _, dist = Geod(ellps="GRS80").inv(lon_c, lat_c, lon_e, lat_e)
    n, ctrl = 17, []
    for j in range(n):
        for i in range(n):
            lo, la = inv.transform(x0 + i / (n - 1) * W * pix, y0 - j / (n - 1) * H * pix)
            ctrl.append([round(lo, 7), round(la, 7)])
    return [round(lon_c, 7), round(lat_c, 7)], math.radians(90 - az), dist / 10_000, {"n": n, "ll": ctrl}


def main():
    with rasterio.open(T1) as r:
        a1 = r.read(1); tr, crs = r.transform, r.crs
    with rasterio.open(T0) as r:
        assert r.transform == tr, "grades 2017/2025 diferentes"
        a0 = r.read(1)
    H, W = a1.shape
    PIX = abs(tr.a); x0, y0 = tr.c, tr.f
    px_ha = PIX * PIX / 1e4
    corr = gpd.read_file(CORR).to_crs(crs)
    inside = ~geometry_mask(corr.geometry, out_shape=a1.shape, transform=tr)
    a0[~inside] = 0; a1[~inside] = 0
    log(f"grade {W} x {H} a {PIX:g} m")

    # códigos MapBiomas -> índice compacto 1..13 da legenda COVE
    lut = np.zeros(256, np.uint8)
    for i, (_, _, _, _, cods) in enumerate(LEG):
        for c in cods:
            lut[c] = i + 1
    sem = sorted(set(np.nonzero(np.bincount(a1.ravel(), minlength=256))[0]) - {0} - {c for *_, cs in LEG for c in cs})
    if sem:
        log("AVISO: códigos fora da legenda (vão para Não Classificada):", sem)
        lut[sem] = len(LEG)
    i0, i1 = lut[a0], lut[a1]
    L_NAT = np.zeros(256, bool); L_NAT[[i + 1 for i, l in enumerate(LEG) if l[3]]] = True     # nativa (índices COVE)
    L_NS = np.zeros(256, bool); L_NS[list(NATIVA_SUPR)] = True
    L_AN = np.zeros(256, bool); L_AN[list(ANTROP)] = True
    sup = L_NS[a0] & L_AN[a1]
    reg = L_AN[a0] & L_NS[a1]
    nat = [L_NAT[i0], L_NAT[i1]]
    log(f"supressão {sup.sum() * px_ha:.1f} ha | regeneração {reg.sum() * px_ha:.1f} ha")

    # 30 m (Col. 11, 2025) reamostrado para a grade de 10 m, para a comparação de resolução
    with rasterio.open(T30) as r:
        a30 = r.read(1); t30 = r.transform
    ri = np.floor((t30.f - (y0 - (np.arange(H) + 0.5) * PIX)) / 30).astype(int).clip(0, a30.shape[0] - 1)
    ci = np.floor((x0 + (np.arange(W) + 0.5) * PIX - t30.c) / 30).astype(int).clip(0, a30.shape[1] - 1)
    i30 = lut[a30[ri][:, ci]]; del a30
    i30[~inside] = 0
    so10 = nat[1] & ~L_NAT[i30]          # nativa a 10 m que o 30 m não mostra
    so30 = ~nat[1] & L_NAT[i30] & inside
    log(f"nativa só no 10 m: {so10.sum() * px_ha:.1f} ha | só no 30 m: {so30.sum() * px_ha:.1f} ha")

    # ---------------- visão geral (blocos de 300 m) ----------------
    Hb, Wb = H // BLOCO, W // BLOCO
    def bl(a):
        return a[: Hb * BLOCO, : Wb * BLOCO].reshape(Hb, BLOCO, Wb, BLOCO)
    nin = bl(inside).sum(axis=(1, 3)).astype(np.float32)
    den = np.maximum(nin, 1)
    frac = lambda m: np.clip(np.rint(bl(m & inside).sum(axis=(1, 3)) / den * 250), 0, 250).astype(np.uint8)
    geral = {"dentro": b64z(np.clip(np.rint(nin / BLOCO ** 2 * 250), 0, 250)), "anos": []}
    for k, idx in enumerate((i0, i1)):
        b = bl(idx)
        cont = np.stack([(b == v).sum(axis=(1, 3)) for v in range(len(LEG) + 1)], axis=-1)
        cont[..., 0] = 0
        dom = cont.argmax(axis=-1).astype(np.uint8); dom[nin == 0] = 0
        z = np.zeros_like(inside)
        geral["anos"].append({"dom": b64z(dom), "nat": b64z(frac(nat[k])),
                              "sup": b64z(frac(sup if k else z)), "reg": b64z(frac(reg if k else z))})
        log(f"  {ANOS[k]}: blocos ok")

    # ---------------- janelas de detalhe ----------------
    cs = lambda m: np.pad(m.astype(np.int32).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    soma = lambda c, r, q: c[r + JANELA, q + JANELA] - c[r, q + JANELA] - c[r + JANELA, q] + c[r, q]
    agr_i = [i + 1 for i, l in enumerate(LEG) if l[1] == "Agricultura"][0]
    C = {"in": cs(inside), "sup": cs(sup), "reg": cs(reg), "agr": cs((i0 != agr_i) & (i1 == agr_i) & inside), "cil": cs(so10)}
    cands = {k: (-1, 0, 0) for k in ("sup", "reg", "agr", "cil")}
    for r in range(0, H - JANELA, 60):
        for q in range(0, W - JANELA, 60):
            if soma(C["in"], r, q) < 0.95 * JANELA * JANELA:
                continue
            for k in cands:
                v = soma(C[k], r, q)
                if v > cands[k][0]:
                    cands[k] = (v, r, q)
    escolha = [("cil", "Matas ciliares que só o 10 m mostra"), ("sup", "Maior supressão 2017–2025"),
               ("agr", "Avanço da agricultura"), ("reg", "Maior regeneração")]
    janelas, usadas = [], []
    for chave, nome in escolha:
        v, r0, c0 = cands[chave]
        if v < 0 or any(abs(r0 - a) < JANELA and abs(c0 - b) < JANELA for a, b in usadas):
            log(f"  [aviso] janela '{nome}' sobreposta ou vazia; ignorada"); continue
        usadas.append((r0, c0))
        sl = (slice(r0, r0 + JANELA), slice(c0, c0 + JANELA))
        janelas.append({"nome": nome, "criterio": chave, "r0": r0, "c0": c0, "n": JANELA,
                        "cls": b64z(np.stack([i0[sl], i1[sl]]).reshape(-1)), "c30": b64z(i30[sl].reshape(-1)),
                        "sup_ha": round(float(sup[sl].sum() * px_ha), 1), "reg_ha": round(float(reg[sl].sum() * px_ha), 1),
                        "so10_ha": round(float(so10[sl].sum() * px_ha), 1)})
        log(f"  janela: {nome} | lin {r0} col {c0} | supressão {janelas[-1]['sup_ha']} ha | só 10 m {janelas[-1]['so10_ha']} ha")

    # ---------------- vetores em coordenadas de célula ----------------
    cel = lambda x, y: [round((x - x0) / PIX, 1), round((y0 - y) / PIX, 1)]
    limite = []
    for g in corr.geometry:
        for pg in (g.geoms if hasattr(g, "geoms") else [g]):
            limite.append([cel(x, y) for x, y in pg.simplify(20).exterior.coords])
    mun = gpd.read_file(MUN).to_crs(crs)
    municipios = []
    def poligonos(g):
        if g.geom_type == "Polygon":
            yield g
        elif hasattr(g, "geoms"):
            for h in g.geoms:
                yield from poligonos(h)
    for _, rr in mun.iterrows():
        linhas = []
        for pg in poligonos(rr.geometry):
            pg = pg.simplify(60)
            for anel in [pg.exterior, *pg.interiors]:
                linhas.append([cel(x, y) for x, y in anel.coords])
        p = rr.geometry.representative_point()
        municipios.append({"nome": NOMES.get(rr.ADM2_NAME, rr.ADM2_NAME), "chave": rr.ADM2_NAME, "rot": cel(p.x, p.y), "linhas": linhas})

    # ---------------- números ----------------
    a_cls = lambda idx: np.bincount(idx.ravel(), minlength=len(LEG) + 1)[1:] * px_ha
    c0_, c1_ = a_cls(i0), a_cls(i1)
    serie = {g: [round(float(c[ids].sum()), 1) for c in (c0_, c1_)] for g, ids, _ in GRUPOS}
    nat_ano = [round(float(c[[i for i, l in enumerate(LEG) if l[3]]].sum()), 1) for c in (c0_, c1_)]
    dest = np.bincount(i1[sup], minlength=len(LEG) + 1)[1:] * px_ha
    ordem = np.argsort(-dest)[:5]
    destino = [[LEG[i][0], round(float(dest[i]), 1), round(float(100 * dest[i] / dest.sum()), 1)] for i in ordem if dest[i] > 0]
    mid = rasterize(((g, k + 1) for k, g in enumerate(mun.geometry)), out_shape=a1.shape, transform=tr, dtype="uint8")
    s_m = np.bincount(mid[sup], minlength=len(mun) + 1)[1:] * px_ha
    r_m = np.bincount(mid[reg], minlength=len(mun) + 1)[1:] * px_ha
    munis = sorted([[NOMES.get(n, n), round(float(s), 1), round(float(rg), 1)] for n, s, rg in zip(mun.ADM2_NAME, s_m, r_m) if s > 0],
                   key=lambda x: -x[1])
    classes_tab = [[l[1], round(float(c0_[i]), 1), round(float(c1_[i]), 1)] for i, l in enumerate(LEG)]
    numeros = {"nativa_ano": nat_ano, "serie": serie, "sup_ano": [round(float(sup.sum() * px_ha), 1)],
               "reg_ano": [round(float(reg.sum() * px_ha), 1)], "sup_total": round(float(sup.sum() * px_ha), 1),
               "reg_total": round(float(reg.sum() * px_ha), 1), "destino": destino, "municipios": munis,
               "so10": round(float(so10.sum() * px_ha), 1), "so30": round(float(so30.sum() * px_ha), 1),
               "nat30": round(float(L_NAT[i30].sum() * px_ha), 1), "area": round(float(inside.sum() * px_ha), 1),
               "classes": classes_tab}
    log(f"nativa {nat_ano[0]} -> {nat_ano[1]} ha; nativa 30 m (2025) {numeros['nat30']} ha")

    cll, th, kk, ctrl = georref(x0, y0, W, H, PIX)
    dados = {
        "meta": {"W": W, "H": H, "pix": PIX, "bloco": BLOCO, "Wb": Wb, "Hb": Hb, "anos": ANOS, "x0": x0, "y0": y0,
                 "crs": "EPSG:31981", "centro_ll": cll, "theta": th, "k": kk, "ctrl": ctrl},
        "classes": [[l[0], l[1], l[2], l[3]] for l in LEG], "grupos": [[g, c] for g, _, c in GRUPOS],
        "geral": geral, "janelas": janelas, "limite": limite, "municipios": municipios, "numeros": numeros,
    }
    js = json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
    html = MODELO.read_text(encoding="utf-8").replace("/*__DADOS__*/null", js)
    SAIDA.write_text(html, encoding="utf-8", newline="\n")
    log(f"visão geral {Wb}x{Hb} | {SAIDA} ({SAIDA.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
