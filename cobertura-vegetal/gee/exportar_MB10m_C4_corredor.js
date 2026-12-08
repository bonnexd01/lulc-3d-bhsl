/*******************************************************************************
 * COBERTURA VEGETAL A 10 m · CORREDOR ECOLÓGICO DA BACIA DO RIO SÃO LOURENÇO
 * MapBiomas 10 m (Sentinel-2), Coleção 4 (2017 a 2025) | SIRGAS 2000 / UTM 21S
 *
 * Exporta para o Google Drive (pasta GEE_exports):
 *   CESL_MB10m_C4_2017.tif, CESL_MB10m_C4_2025.tif   classes (byte), recorte do corredor
 *   CESL_MB10m_C4_areas.csv                           área (ha) por classe e ano (conferência V3)
 *
 * Os dois anos saem na MESMA grade de 10 m, alinhada à grade de 30 m da Col. 11
 * (origem 686670 E, 8267520 N), para a comparação pixel a pixel funcionar.
 *
 * Como usar:
 *   1. Cole no Code Editor e clique em Run.
 *   2. No Console, confira "Assets encontrados" e "Asset usado". Se o detector
 *      escolher o asset errado, cole o ID certo em ASSET_MANUAL e rode de novo.
 *   3. Em Tasks, clique em RUN nas três exportações.
 *   4. Baixe os arquivos do Drive para a pasta dados_10m/ e rode:
 *        python -I mapa_cobertura_vegetal.py --fonte s10
 ******************************************************************************/

var ANOS   = [2017, 2025];
var CRS    = 'EPSG:31981';
var TRANSF = [10, 0, 686670, 0, -10, 8267520];   // grade de 10 m encaixada na de 30 m
var FOLDER = 'GEE_exports';
var RAIZ   = 'projects/mapbiomas-public/assets/brazil/lulc_10m';
var ASSET_MANUAL = '';   // ex.: RAIZ + '/collection4/<nome_do_asset>'

var corridor = ee.FeatureCollection('projects/ee-davidaranha/assets/corredor_ecologico');
var geom = corridor.geometry();
var regiao = ee.Geometry.Rectangle([686670, 8117550, 836220, 8267520], CRS, false);

// ------------------------------------------------------------ descobrir o asset
function listar(pasta) {
  try { return ee.data.listAssets(pasta).assets || []; } catch (e) { return []; }
}
var achados = [];
listar(RAIZ).forEach(function (a) {
  if (a.type === 'FOLDER') { listar(a.name).forEach(function (b) { achados.push(b); }); }
  else { achados.push(a); }
});
print('Assets encontrados em lulc_10m:', achados.map(function (a) { return a.type + '  ' + a.name; }));

function numColecao(nome) { var m = nome.match(/collection(\d+)/); return m ? parseInt(m[1], 10) : 0; }
var candidatos = achados.filter(function (a) {
  return /integration|coverage|lulc/i.test(a.name) && a.type !== 'FOLDER';
}).sort(function (x, y) { return numColecao(y.name) - numColecao(x.name); });
var escolhido = ASSET_MANUAL ? {name: ASSET_MANUAL, type: ee.data.getAsset(ASSET_MANUAL).type}
                             : candidatos[0];
if (!escolhido) { throw new Error('Nenhum asset de LULC 10 m encontrado; preencha ASSET_MANUAL.'); }
print('Asset usado:', escolhido.type + '  ' + escolhido.name);

// Aceita Image (bandas classification_AAAA) ou ImageCollection (propriedade year)
function classes(ano) {
  var img;
  if (escolhido.type === 'IMAGE') {
    img = ee.Image(escolhido.name).select('classification_' + ano);
  } else {
    img = ee.ImageCollection(escolhido.name).filter(ee.Filter.eq('year', ano)).mosaic();
  }
  return img.clip(geom).toByte().rename('classe');
}
if (escolhido.type === 'IMAGE') {
  print('Bandas do asset (confirme 2017 e 2025):', ee.Image(escolhido.name).bandNames());
}

// ------------------------------------------------------------ visualização
var CORES = {3: '1f8d49', 4: '7dc975', 9: '7a5900', 11: '519799', 12: 'd6bc74',
  15: 'edde8e', 21: 'ffefc3', 24: 'd4271e', 25: 'db4d4f', 29: 'ffaa5f', 31: '091077',
  33: '2532e4', 39: 'f5b3c8', 41: 'f54ca9', 62: 'ff69b4'};
var palette = [];
for (var i = 0; i <= 75; i++) { palette.push(CORES[i] || 'bdbdbd'); }
Map.centerObject(corridor, 10);

// ------------------------------------------------------------ exportações
var linhas = ee.FeatureCollection([]);
ANOS.forEach(function (ano) {
  var lulc = classes(ano);
  Map.addLayer(lulc, {min: 0, max: 75, palette: palette}, 'MapBiomas 10 m ' + ano, ano === 2025);
  var areas = ee.Image.pixelArea().divide(1e4).addBands(lulc)
    .reduceRegion({reducer: ee.Reducer.sum().group(1, 'classe'), geometry: geom,
                   crs: CRS, crsTransform: TRANSF, maxPixels: 1e13, tileScale: 4});
  linhas = linhas.merge(ee.FeatureCollection(ee.List(areas.get('groups')).map(function (g) {
    g = ee.Dictionary(g);
    return ee.Feature(null, {ano: ano, classe: g.get('classe'), area_ha: g.get('sum')});
  })));
  Export.image.toDrive({image: lulc, description: 'CESL_MB10m_C4_' + ano, folder: FOLDER,
    fileNamePrefix: 'CESL_MB10m_C4_' + ano, region: regiao, crs: CRS, crsTransform: TRANSF,
    maxPixels: 1e13, fileDimensions: 16384, fileFormat: 'GeoTIFF',
    formatOptions: {cloudOptimized: true}});
});
Map.addLayer(ee.Image().byte().paint(corridor, 1, 2), {palette: '000000'}, 'Corredor');
print('Área por classe e ano (ha):', linhas);
Export.table.toDrive({collection: linhas, description: 'CESL_MB10m_C4_areas', folder: FOLDER,
  fileNamePrefix: 'CESL_MB10m_C4_areas', fileFormat: 'CSV'});
