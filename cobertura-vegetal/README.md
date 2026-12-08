# Cobertura vegetal em 3D · Corredor do Rio São Lourenço (MT), 2017–2025

**Página:** https://bonnexd01.github.io/lulc-3d-bhsl/cobertura-vegetal/

Esta é a versão 3D da prancha COVE-10 (Mapa de Cobertura Vegetal) do Corredor Ecológico da Bacia do Rio São Lourenço. Os dados são do MapBiomas 10 m, Coleção 4 (Sentinel-2), para 2017 e 2025, e os pixels estão agrupados nas classes da legenda COVE. O motor 3D (MapLibre + Three.js) é o mesmo da página principal deste repositório.

O que a página mostra:
- o corredor em blocos de 300 m sobre o relevo (SRTM) e a imagem de satélite, colorido pela classe dominante ou pela mudança desde 2017;
- a linha do tempo de 2017 a 2025, com a tabela de classes, o destino da vegetação suprimida e os municípios;
- quatro janelas de detalhe em pixels de 10 m: matas ciliares que só o 10 m mostra, maior supressão, avanço da agricultura e maior regeneração;
- o botão **30 m × 10 m**, que mostra lado a lado, no mesmo lugar, a Coleção 11 (Landsat, 30 m) e a Coleção 4 (Sentinel, 10 m);
- um modo apresentação: tour guiado com gravação de vídeo MP4.

Principais números: a vegetação nativa passa de 287.139 ha em 2017 para 267.598 ha em 2025. No período, a supressão bruta é de 28.535 ha e a regeneração, de 9.212 ha. Em 2025, o 10 m mostra 37.285 ha de vegetação nativa que o 30 m não capta.

As áreas vêm da contagem de pixels de um mapa de classificação e ainda não foram ajustadas pela acurácia (Olofsson et al., 2014). Elas descrevem o mapa; não são uma estimativa de área com intervalo de confiança.

## Código

| Arquivo | Função |
|---|---|
| `gee/exportar_MB10m_C4_corredor.js` | Exporta do Earth Engine os rasters de 10 m (2017 e 2025) e o CSV de áreas |
| `scripts/mapa_cobertura_vegetal.py` | Gera a prancha COVE em A3 (`--fonte c11` para 30 m, `--fonte s10` para 10 m) |
| `scripts/exportar_visualizacao_3d_cove.py` | Lê os rasters, monta os dados e preenche o modelo, gerando o HTML 3D |
| `web/visualizador_cove_3d.template.html` | Modelo da página 3D; os dados entram no lugar de `/*__DADOS__*/null` |

Os scripts esperam os rasters em `dados_10m/` e o limite do corredor na pasta de dados do projeto. Os rasters não estão no repositório porque são grandes; dá para reproduzi-los com o script do GEE. Depois de gerar o HTML, copie-o para `docs/cobertura-vegetal/index.html`.
