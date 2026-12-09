# Talhões e conversão em 3D · Fields of The World × MapBiomas, 2018 a 2025

**Página:** https://bonnexd01.github.io/lulc-3d-bhsl/ftw-conversao/

Esta página cruza duas fontes no Corredor Ecológico da Bacia do Rio São Lourenço (MT):

- **MapBiomas Coleção 11 (30 m):** diz onde a vegetação nativa de 2018 virou pastagem ou agricultura em 2025, e onde a pastagem virou lavoura;
- **Fields of The World, 2ª edição** (Taylor Geospatial, CC BY 4.0, [source.coop/ftw/global-data-2e](https://source.coop/ftw/global-data-2e)): mapa global de talhões agrícolas feito por rede neural sobre o Sentinel-2.

O que a página mostra:

- hexágonos de 32 km² em 3D, coloridos e com altura segundo o índice escolhido;
- os cinco modos de leitura: a conversão do MapBiomas e os quatro estilos de índice do próprio FTW (**coverage**, **count**, **avg-size** e **field-prob**), com as mesmas cores e classes dos estilos publicados no source.coop;
- os talhões do FTW de 2025 e de 2018 em 3D (altura = score do modelo), com a comparação 2018 × 2025;
- os pixels convertidos de 30 m;
- um recorte de 20 × 20 km a 2,5 m com os rasters do FTW: probabilidade de talhão (field), de borda (boundary) e a variação 2018 a 2025;
- um modo apresentação com 12 passos (setas do teclado, espaço para pausar, Esc para sair).

Principais números (2018 a 2025):

| Conversão | Área (ha) | Com talhão FTW em 2025 |
|---|---:|---:|
| vegetação nativa para pastagem | 12.338 | 4,9 % |
| vegetação nativa para agricultura | 61 | 17,8 % |
| pastagem para agricultura | 3.670 | 37,8 % |

O FTW mapeia 11.262 talhões em 2018 e 9.398 em 2025 no corredor.

## Como ler

O FTW só inclui talhões que se sobrepõem pelo menos 5 % a áreas de cultivo, então **não mapeia pastagem**. Por isso ele quase não enxerga a principal conversão do corredor, que é de vegetação nativa para pastagem. O FTW funciona como camada de talhões e de índices; a conversão vem do MapBiomas.

Cada ano do FTW é uma predição independente, e o id de um talhão não se mantém entre os anos. A comparação 2018 × 2025 é feita por sobreposição espacial.

As áreas vêm da contagem de pixels de mapas de classificação e não foram ajustadas pela acurácia.

## Código

| Arquivo | Função |
|---|---|
| `scripts/exportar_ftw_3d.py` | Lê as camadas da análise, reprojeta os rasters para Web Mercator, grava os GeoJSON, PNG e WebP em `docs/ftw-conversao/dados/` e copia a página |
| `web/index.html` | Página (MapLibre GL, relevo AWS Terrain Tiles, imagem Esri World Imagery) |

As camadas de entrada vêm da análise do Artigo 9 (`ftw_baixar_recorte.py` e `ftw_conversao_pastagem_agricultura.py`), que baixa o recorte do FTW do source.coop e cruza com o MapBiomas. Elas não estão no repositório porque são grandes.

Para ver localmente, sirva a pasta por HTTP (a página não abre direto do arquivo):

```
python -m http.server 8000 --directory docs/ftw-conversao
```

![Hexágonos de conversão sobre o corredor](../docs/ftw-conversao/preview.jpg)
