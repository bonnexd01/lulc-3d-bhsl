// Roteiro do vídeo do hexágono (LinkedIn, 1080 x 1350, 30 fps).
// É injetado na página docs/ftw-conversao/index.html pelo gravar_video.py; cada quadro chama VID.quadro(t).
(() => {
  const DUR = 36;
  const BASE = '../../ftw-conversao/video/dados/';
  const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const seg = (t, a, b) => cl((t - a) / (b - a));
  const eio = x => x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
  const eout = x => 1 - Math.pow(1 - x, 3);
  const eback = x => { const c1 = 1.5, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };
  const lerp = (a, b, u) => a + (b - a) * u;
  const fmt = (v, d = 0) => Number(v).toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d });
  const janela = (t, a, b, ent = 0.5, sai = 0.45) => Math.min(seg(t, a, a + ent), 1 - seg(t, b - sai, b));

  let H, CAM, ultimoMb = -1, cenaAtual = '';

  function voo(c0, c1, u) {
    const z = lerp(c0.zoom, c1.zoom, u);
    const s0 = 2 ** -c0.zoom, s1 = 2 ** -c1.zoom, s = 2 ** -z;
    const w = Math.abs(s1 - s0) < 1e-12 ? u : (s - s0) / (s1 - s0);
    const m0 = maplibregl.MercatorCoordinate.fromLngLat(c0.center), m1 = maplibregl.MercatorCoordinate.fromLngLat(c1.center);
    const c = new maplibregl.MercatorCoordinate(lerp(m0.x, m1.x, w), lerp(m0.y, m1.y, w)).toLngLat();
    return { center: [c.lng, c.lat], zoom: z, pitch: lerp(c0.pitch, c1.pitch, u), bearing: lerp(c0.bearing, c1.bearing, u) };
  }
  const com = (c, o) => Object.assign({}, c, o);

  function camera(t) {
    const { cor, hex } = CAM;
    if (t < 4.6) return com(cor, { bearing: lerp(-16, -8, t / 4.6) });
    if (t < 9.2) return voo(com(cor, { bearing: -8 }), com(hex, { bearing: 14 }), eio(seg(t, 4.6, 9.2)));
    if (t < 31) {
      const u = seg(t, 9.2, 31);
      const extra = eio(seg(t, 25.5, 30)) * 0.35;
      return com(hex, { bearing: lerp(14, 62, u), pitch: lerp(hex.pitch, hex.pitch + 6, eio(seg(t, 25.5, 29.5))), zoom: hex.zoom + extra });
    }
    const fim = com(cor, { bearing: 4, pitch: 46 });
    const ini = com(hex, { bearing: 62, pitch: hex.pitch + 6, zoom: hex.zoom + 0.35 });
    return voo(ini, fim, eio(seg(t, 31, 34.6)));
  }

  // ---------------- textos ----------------
  const chip = (cor, txt) => `<span class="v-chip"><i style="background:${cor}"></i>${txt}</span>`;
  const CONVC = [['#e3a81d', 'nativa → pastagem'], ['#c2185b', 'nativa → agricultura'], ['#7b3fa0', 'pastagem → agricultura']];
  function cenas() {
    const a18 = H.area_ha['2018'], a25 = H.area_ha['2025'];
    const nat18 = a18['vegetação nativa'], nat25 = a25['vegetação nativa'];
    const sav18 = a18['formação savânica'], sav25 = a25['formação savânica'];
    const gr = Object.fromEntries(H.grupos.map(([id, n, c]) => [n, c]));
    const legMb = [chip(gr['formação florestal'], 'floresta'), chip(gr['formação savânica'], 'savana (cerrado)'), chip(gr['formação campestre e área úmida'], 'campo e área úmida'),
      chip(gr['pastagem'], 'pastagem'), chip(gr['agricultura'], 'agricultura'), chip(gr['mosaico de usos'], 'mosaico de usos')].join('');
    return [
      { id: 'a', a: 0, b: 4.6, ent: 0.01,
        kicker: 'Corredor do Rio São Lourenço · MT', tit: 'Para onde foi a vegetação nativa?', sub: 'MapBiomas × Fields of The World · 2018 → 2025',
        num: '16.068 ha', txt: 'mudaram de uso no corredor entre 2018 e 2025', leg: CONVC.map(c => chip(...c)).join('') },
      { id: 'b', a: 4.6, b: 9.2,
        kicker: 'Zoom em um hexágono de 32 km²', tit: `${H.municipio} (MT)`, sub: 'o hexágono que mais perdeu vegetação nativa no corredor' },
      { id: 'c', a: 9.2, b: 14.2,
        kicker: 'MapBiomas Coleção 11 · pixels de 30 m', tit: 'Como era em 2018', ano: true,
        rot: 'vegetação nativa no hexágono', num: () => `${fmt(nat18)} ha`, leg: legMb },
      { id: 'd', a: 14.2, b: 20.2,
        kicker: 'MapBiomas Coleção 11 · pixels de 30 m', tit: 'Sete anos depois', ano: true,
        rot: 'vegetação nativa no hexágono', num: t => `${fmt(lerp(nat18, nat25, H._p(t)))} ha`,
        txt: t => H._p(t) >= 1 ? `−${fmt(nat18 - nat25)} ha (−${fmt(100 * (nat18 - nat25) / nat18)} %)` : '&nbsp;', leg: legMb },
      { id: 'e', a: 20.2, b: 25.6,
        kicker: 'Só neste hexágono, 2018 → 2025', tit: `${fmt(H.conversao_ha['1'])} ha de vegetação nativa viraram pastagem`,
        rot: 'a savana (cerrado) encolheu', num: `${fmt(100 * (sav18 - sav25) / sav18)} %`, txt: `de ${fmt(sav18)} ha para ${fmt(sav25)} ha`,
        leg: CONVC.map(c => chip(...c)).join('') },
      { id: 'f', a: 25.6, b: 31.2,
        kicker: 'Fields of The World · talhões de 2025', tit: `O mapa global de talhões vê só ${fmt(H.pct_conv_com_ftw)} % dessa conversão`,
        sub: 'o FTW mapeia lavoura; aqui a vegetação virou pasto', rot: 'talhões do FTW no hexágono', num: `${H.talhoes_ftw_2025}`,
        txt: 'altura de cada bloco = confiança do modelo',
        leg: chip('#38d6c4', 'talhão sobre área convertida') + chip('#b9c7c0', 'talhão fora da conversão') },
      { id: 'g', a: 31.2, b: DUR + 1,
        kicker: 'No corredor inteiro', tit: '12.338 ha de nativa viraram pastagem. O FTW vê 4,9 %.',
        sub: 'Um mapa global de lavouras não capta a conversão para pastagem.',
        rot: 'mapa 3D interativo', num: '<span class="v-url">bonnexd01.github.io/lulc-3d-bhsl/ftw-conversao</span>',
        txt: 'David Albuquerque Aranha · UFR' },
    ];
  }

  function montarDom() {
    const css = document.createElement('style');
    css.textContent = `
      #pnl-esq,#pnl-dir,#legenda,#tour,#carregando,.maplibregl-ctrl-bottom-right,.maplibregl-ctrl-bottom-left,.maplibregl-ctrl-top-right,.mun,.mk,.maplibregl-ctrl-attrib{display:none!important}
      #vid{position:fixed;inset:0;pointer-events:none;z-index:60;font-family:Manrope,sans-serif;color:#fff}
      #vid .grad-t{position:absolute;left:0;right:0;top:0;height:470px;background:linear-gradient(180deg,rgba(5,11,12,.94) 0%,rgba(5,11,12,.72) 55%,rgba(5,11,12,0) 100%)}
      #vid .grad-b{position:absolute;left:0;right:0;bottom:0;height:500px;background:linear-gradient(0deg,rgba(5,11,12,.95) 0%,rgba(5,11,12,.75) 55%,rgba(5,11,12,0) 100%)}
      #v-topo{position:absolute;left:72px;right:72px;top:74px}
      #v-kicker{font-weight:700;font-size:25px;letter-spacing:.16em;text-transform:uppercase;color:#f4dc9c}
      #v-tit{font-family:'Bricolage Grotesque',sans-serif;font-weight:800;font-size:66px;line-height:1.04;margin-top:16px;letter-spacing:-.01em}
      #v-sub{font-size:28px;line-height:1.3;color:#d5e0db;margin-top:16px;font-weight:500}
      #v-base{position:absolute;left:72px;right:72px;bottom:112px}
      #v-rot{font-size:24px;color:#b9c7c0;font-weight:600;letter-spacing:.02em}
      #v-num{font-family:'Bricolage Grotesque',sans-serif;font-weight:800;font-size:92px;line-height:1;margin-top:6px;color:#f4dc9c;font-variant-numeric:tabular-nums}
      #v-num .v-url{font-family:Manrope,sans-serif;font-size:36px;font-weight:700;color:#f4dc9c;letter-spacing:0}
      #v-txt{font-size:28px;color:#e7efeb;margin-top:10px;font-weight:600;min-height:34px}
      #v-leg{display:flex;flex-wrap:wrap;gap:10px 22px;margin-top:22px}
      .v-chip{display:inline-flex;align-items:center;gap:10px;font-size:22px;font-weight:600;color:#e7efeb}
      .v-chip i{width:20px;height:20px;border-radius:5px;display:inline-block;box-shadow:0 0 0 1px rgba(255,255,255,.25)}
      #v-ano{position:absolute;right:72px;top:300px;font-family:'Bricolage Grotesque',sans-serif;font-weight:800;font-size:120px;line-height:1;color:#fff;
        text-shadow:0 4px 30px rgba(0,0,0,.6);font-variant-numeric:tabular-nums}
      #v-fonte{position:absolute;left:72px;right:72px;bottom:44px;font-size:17px;color:rgba(231,239,235,.62);font-weight:500}
      #v-barra{position:absolute;left:0;top:0;height:6px;background:#f4dc9c}`;
    document.head.appendChild(css);
    const d = document.createElement('div');
    d.id = 'vid';
    d.innerHTML = `<div class="grad-t"></div><div class="grad-b"></div><div id="v-barra"></div>
      <div id="v-topo"><div id="v-kicker"></div><div id="v-tit"></div><div id="v-sub"></div></div>
      <div id="v-ano"></div>
      <div id="v-base"><div id="v-rot"></div><div id="v-num"></div><div id="v-txt"></div><div id="v-leg"></div></div>
      <div id="v-fonte">Dados: MapBiomas Coleção 11 · Fields of The World 2ª ed. (Taylor Geospatial, CC BY 4.0) · Imagem: Esri</div>`;
    document.body.appendChild(d);
  }

  function textos(t) {
    const L = H._cenas;
    const c = L.find(x => t >= x.a && t < x.b) || L[L.length - 1];
    const $ = id => document.getElementById(id);
    const v = f => typeof f === 'function' ? f(t) : (f || '');
    if (cenaAtual !== c.id) {
      cenaAtual = c.id;
      $('v-kicker').innerHTML = c.kicker || ''; $('v-tit').innerHTML = c.tit || ''; $('v-sub').innerHTML = c.sub || '';
      $('v-rot').innerHTML = c.rot || ''; $('v-leg').innerHTML = c.leg || '';
      $('v-sub').style.display = c.sub ? 'block' : 'none';
    }
    $('v-num').innerHTML = v(c.num); $('v-txt').innerHTML = v(c.txt);
    const op = janela(t, c.a, c.b, c.ent ?? 0.5, c.id === 'g' ? 0 : 0.45);
    const dy = (1 - eout(seg(t, c.a, c.a + 0.6))) * 26;
    for (const id of ['v-topo', 'v-base']) { $(id).style.opacity = op; $(id).style.transform = `translateY(${id === 'v-topo' ? -dy : dy}px)`; }
    const temAno = c.ano;
    $('v-ano').style.opacity = temAno ? janela(t, 9.2, 20.2, 0.5, 0.45) : 0;
    $('v-ano').textContent = t < 14.6 ? '2018' : String(2018 + Math.round(7 * H._p(t)));
    $('v-barra').style.width = `${100 * t / DUR}%`;
  }

  // ---------------- camadas ----------------
  function camadas(t) {
    const hexOp = t < 4.6 ? 0.82 : t < 31 ? 0.82 * (1 - seg(t, 5.6, 7.6)) : 0.82 * seg(t, 32.4, 34.4);
    map.setPaintProperty('hex', 'fill-extrusion-opacity', Math.max(0.001, hexOp));
    map.setLayoutProperty('hex', 'visibility', hexOp > 0.002 ? 'visible' : 'none');
    const convOp = t < 31 ? 0.95 * (1 - seg(t, 6, 8)) : 0.95 * seg(t, 32.4, 34.4);
    map.setPaintProperty('conv-pix', 'raster-opacity', convOp);
    const masc = t < 31 ? seg(t, 6.2, 8.4) * 0.66 : 0.66 * (1 - seg(t, 31.2, 32.8));
    map.setPaintProperty('vmask', 'fill-opacity', masc);
    const pulso = 0.55 + 0.45 * Math.sin(t * Math.PI * 1.6);
    const brilho = t < 2.4 ? 0 : t < 4.6 ? seg(t, 2.4, 3.2) * pulso : t < 31.6 ? 1 : 1 - seg(t, 31.6, 33);
    map.setPaintProperty('vhex-glow', 'line-opacity', 0.9 * brilho);
    map.setPaintProperty('vhex-line', 'line-opacity', brilho);
    const mbOp = t < 9.2 ? 0 : t < 20.2 ? 0.93 * seg(t, 9.2, 10.2) : t < 31 ? lerp(0.93, 0.14, seg(t, 20.2, 21.2)) : 0.14 * (1 - seg(t, 31, 32.2));
    map.setPaintProperty('vmb', 'raster-opacity', mbOp);
    const k = Math.round(H._p(t) * H.n_passos);
    if (k !== ultimoMb) { ultimoMb = k; map.getSource('vmb').updateImage({ url: `${BASE}mb_${String(k).padStart(3, '0')}.png` }); }
    const cvOp = t < 20.4 ? 0 : t < 31 ? seg(t, 20.4, 21.4) * (t < 25.6 ? 0.85 + 0.15 * Math.sin((t - 20.4) * Math.PI * 1.4) : 0.95) : 0.95 * (1 - seg(t, 31, 32.2));
    map.setPaintProperty('vconv', 'raster-opacity', cl(cvOp));
    const sobe = t < 25.8 ? 0 : t < 31 ? eback(seg(t, 25.8, 28.2)) : 1 - eio(seg(t, 31, 32.4));
    map.setPaintProperty('vtal', 'fill-extrusion-height', ['*', ['get', 's'], 10 * Math.max(0, sobe)]);
    map.setPaintProperty('vtal', 'fill-extrusion-opacity', sobe > 0.01 ? 0.93 : 0);
    map.setLayoutProperty('vtal', 'visibility', sobe > 0.005 ? 'visible' : 'none');
  }

  async function preparar(h) {
    H = h;
    H._p = t => eio(seg(t, 14.6, 18.6));
    H._cenas = cenas();
    map.stop();
    map.setTerrain(null);   // com relevo, o MapLibre não redesenha as imagens quando a opacidade muda (cache de textura por tile)
    if (typeof tourParar === 'function') try { tourParar(); } catch (e) {}
    for (const a of ['t2025', 't2018', 't2018-linha', 'hotbox', 'hex-base']) map.setLayoutProperty(a, 'visibility', 'none');
    map.addSource('vmb', { type: 'image', url: `${BASE}mb_000.png`, coordinates: h.cantos });
    map.addSource('vconv', { type: 'image', url: `${BASE}conv.png`, coordinates: h.cantos });
    map.addSource('vhex', { type: 'geojson', data: { type: 'Feature', geometry: h.hexagono } });
    map.addSource('vmask', { type: 'geojson', data: { type: 'Feature', geometry: h.mascara } });
    map.addSource('vtal', { type: 'geojson', data: `${BASE}talhoes_hex.geojson` });
    map.addLayer({ id: 'vmb', type: 'raster', source: 'vmb', paint: { 'raster-opacity': 0, 'raster-resampling': 'nearest', 'raster-fade-duration': 0 } }, 'limite');
    map.addLayer({ id: 'vconv', type: 'raster', source: 'vconv', paint: { 'raster-opacity': 0, 'raster-resampling': 'nearest', 'raster-fade-duration': 0 } }, 'limite');
    map.addLayer({ id: 'vmask', type: 'fill', source: 'vmask', paint: { 'fill-color': '#040a0b', 'fill-opacity': 0 } }, 'hex-base');
    map.addLayer({ id: 'vhex-glow', type: 'line', source: 'vhex', paint: { 'line-color': '#f4dc9c', 'line-width': 12, 'line-blur': 8, 'line-opacity': 0 } }, 'hex-base');
    map.addLayer({ id: 'vhex-line', type: 'line', source: 'vhex', paint: { 'line-color': '#fff7dc', 'line-width': 2.6, 'line-opacity': 0 } }, 'hex-base');
    map.addLayer({ id: 'vtal', type: 'fill-extrusion', source: 'vtal', layout: { visibility: 'none' },
      paint: { 'fill-extrusion-color': ['match', ['coalesce', ['get', 'c'], 0], 0, '#b9c7c0', '#38d6c4'], 'fill-extrusion-opacity': 0.93, 'fill-extrusion-vertical-gradient': true } });
    map.setPaintProperty('sat', 'raster-fade-duration', 0);

    const lat = h.centro[1] * Math.PI / 180;
    const zHex = Math.log2(78271.52 * Math.cos(lat) * 1080 / (h.largura_m * 1.3));
    const cc = map.cameraForBounds(BB, { padding: { top: 350, bottom: 350, left: 40, right: 40 } });
    map.setPadding({ top: 270, bottom: 330, left: 0, right: 0 });
    CAM = {
      cor: { center: [cc.center.lng, cc.center.lat], zoom: cc.zoom, pitch: 48, bearing: -12 },
      hex: { center: h.centro, zoom: zHex, pitch: 52, bearing: 14 },
    };
    montarDom();
    await document.fonts.ready;
    return { DUR, CAM };
  }

  function quadro(t) {
    map.jumpTo(camera(t));
    camadas(t);
    textos(t);
  }

  window.VID = { preparar, quadro, DUR };
})();
