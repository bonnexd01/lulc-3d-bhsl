# O corredor em três camadas · Corredor Ecológico do Rio São Lourenço (MT), 2014–2024

Apresentação do projeto em formato de *story map*. O mapa fica fixo ao lado do texto e muda de camada, ano e enquadramento conforme a rolagem. A página junta os resultados de três estudos sobre o mesmo corredor, entre o planalto do Cerrado e a planície do Pantanal:

1. **Uso da terra** (MapBiomas Coleção 11): quanto de vegetação nativa foi suprimido e regenerado de 2014 a 2024, para onde foi e onde se concentrou.
2. **Fragmentação e conectividade**: núcleo, borda e ilhota; ECA e dPC; processos espaciais em células de 5 km.
3. **Estrutura do dossel (ICEA)**: o mesmo índice calculado com três mapas globais de altura (LANG, GEDI e META), validado com o lidar GEDI.

**Página:** https://bonnexd01.github.io/lulc-3d-bhsl/apresentacao/

> *English summary.* Scroll-driven story map (MapLibre GL) presenting three studies of the São Lourenço River Basin ecological corridor (Mato Grosso, Brazil): land-use change 2014–2024, habitat fragmentation and connectivity, and canopy structure from three global canopy height maps validated against GEDI lidar. Interface in Portuguese.

## Como usar

- **Rolar** a página muda a cena do mapa. Mexer no mapa deixa o mapa livre até a próxima seção; o botão *Voltar ao roteiro* devolve o controle à rolagem.
- **Camadas e linha do tempo:** escolha a camada, anime o uso da terra ano a ano e ajuste a opacidade.
- **Cortina:** compare duas camadas lado a lado arrastando a barra do meio.
- **Citações:** clique numa citação para ver a referência completa com o DOI.

## Sem internet ou sem servidor

`docs/apresentacao/index.html` precisa ser servido por HTTP (GitHub Pages ou `python -m http.server --directory docs/apresentacao`). Aberto direto do disco, o navegador bloqueia as camadas.

Para abrir com duplo clique, use **`docs/apresentacao/Apresentacao_Corredor_BHSL.html`**, que traz o limite e todas as camadas embutidos (11 MB). O satélite de fundo e a biblioteca do mapa ainda vêm da internet.

## Visualizadores 3D

- [Corredor no tempo](https://bonnexd01.github.io/lulc-3d-bhsl/): uso e cobertura 2014–2024 em 3D.
- [Remanescentes em 3D](https://bonnexd01.github.io/fragconn-3d-bhsl/): fragmentação e conectividade.
- [Dossel em 3D](https://bonnexd01.github.io/icea-canopy-3d-bhsl/): ICEA dos três mapas de altura e pegadas GEDI.

## Como a página é gerada

O gerador grava em `docs/` ao lado de `scripts/`; o conteúdo publicado é copiado para `docs/apresentacao/` deste repositório.

| Arquivo | Função |
|---|---|
| `web/apresentacao.template.html` | modelo da página (HTML, CSS e JS, sem números digitados) |
| `scripts/gerar_apresentacao.py` | lê os resultados dos três estudos, reprojeta as camadas para EPSG:3857 (~60 m), grava `docs/camadas/*.png`, `docs/corredor.geojson` e `docs/index.html` |
| `scripts/empacotar_offline.py` | monta `Apresentacao_Corredor_BHSL.html` com tudo embutido |

Todos os números da página vêm dos arquivos de resultado dos estudos. Para regenerar é preciso ter as pastas dos três artigos (dados de entrada não incluídos neste repositório):

```
python scripts/gerar_apresentacao.py --raiz <pasta que contém as pastas dos artigos>
```

Dependências: `numpy`, `pandas`, `geopandas`, `rasterio`, `pillow`.

## Limitações

As camadas foram reamostradas para cerca de 60 m e servem para visualização. Para análise, use os GeoTIFFs originais. As demais limitações de cada estudo estão na seção *Limitações* da página.

## Dados e licença

- Dados e código da análise de fragmentação: Aranha, D. A. (2026), Zenodo, https://doi.org/10.5281/zenodo.24137643
- Uso e cobertura: Projeto MapBiomas, Coleção 11 (CC BY 4.0).
- Altura do dossel: Lang et al. (2023, ETH Zürich), Potapov et al. (2021, GLAD/UMD), Tolan et al. (2024, Meta e WRI). Lidar: NASA GEDI L2A/L2B v002.
- Imagem de fundo: © Esri, Maxar, Earthstar Geographics.

Código: MIT (ver `LICENSE` na raiz). Camadas derivadas em `docs/apresentacao/camadas`: CC BY 4.0, com atribuição às fontes acima.

Autor: David Albuquerque Aranha, Programa de Pós-Graduação em Geografia, Universidade Federal de Rondonópolis (UFR). ORCID [0009-0005-1631-1676](https://orcid.org/0009-0005-1631-1676).
