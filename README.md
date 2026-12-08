# Sistema de Bioanálise de Solo 🌱

Este repositório contém a aplicação web interativa **Sistema de Bioanálise de Solo**, construída utilizando Python e a biblioteca Streamlit. O sistema permite o carregamento, higienização, cruzamento geográfico e análise estatística de planilhas de atributos de solo.

## Funcionalidades
1. **Ajuste de Planilhas:** Padronização de textos e correção de vírgulas de dados exportados do Excel.
2. **Adicionar Novas Informações:** Cruzamento de planilhas com a base oficial de municípios brasileiros via Código IBGE.
3. **Mapa de Amostras:** Exploração geoespacial das amostras importadas.
4. **Cálculo de NCs (Níveis Críticos):** Estabelecimento dinâmico de limiares estatísticos (Empíricos e Lognormais) para indicadores de solo.
5. **Estruturação de Equações:** Ferramenta interativa de engenharia de fórmulas matemáticas, validada em tempo real.
6. **Cálculo da Sigmoide:** Simuladores visuais interativos e processamento em lote da qualidade global dos indicadores.

## Como Executar o Projeto Localmente

**1. Clone o repositório:**
```bash
git clone <url-do-repositorio>
cd <nome-da-pasta>
```

**2. Instale as dependências:**
Crie um ambiente virtual (recomendado) e instale as bibliotecas necessárias:
```bash
pip install -r requirements.txt
```

**3. Configure as variáveis de ambiente (Secrets):**
Crie uma pasta `.streamlit` na raiz do projeto e dentro dela crie o arquivo `secrets.toml` copiando a estrutura do `secrets.exemplo.toml`:
```bash
mkdir .streamlit
cp secrets.exemplo.toml .streamlit/secrets.toml
```
*Não se esqueça de preencher as suas senhas de acesso locais dentro do arquivo `secrets.toml`.*

**4. Inicie a aplicação:**
```bash
streamlit run analise_solo.py
```

## Configuração em Nuvem (Streamlit Community Cloud)
Para publicar a aplicação, conecte este repositório à sua conta no Streamlit Cloud. 
Na área administrativa do seu App no Streamlit Cloud, acesse **Settings > Secrets** e cole o conteúdo correspondente ao `secrets.exemplo.toml`, preenchendo o Token do GitHub e as senhas finais.
