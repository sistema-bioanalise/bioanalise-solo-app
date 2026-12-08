# 🌱 Sistema de Bioanálise de Solo

Aplicação web interativa desenvolvida em **Python** e **Streamlit** para higienização de planilhas edáficas, enriquecimento geográfico e climático, visualização espacial de amostras, cálculo adaptativo de Níveis Críticos (NCs) e avaliação da qualidade do solo por meio de funções sigmoides.

---

## 📋 Sumário

- [Visão Geral e Fluxo de Dados](#-visão-geral-e-fluxo-de-dados)
- [Funcionalidades do Sistema](#-funcionalidades-do-sistema)
- [Estrutura do Repositório](#-estrutura-do-repositório)
- [Padrão das Planilhas de Entrada](#-padrão-das-planilhas-de-entrada)
- [Como Executar Localmente](#-como-executar-localmente)
- [Deploy e Configuração de Secrets](#-deploy-e-configuração-de-secrets)
- [Arquitetura Técnica e Formulação Matemática](#-arquitetura-técnica-e-formulação-matemática)
- [Guia Rápido para Manutenção e Extensão](#-guia-rápido-para-manutenção-e-extensão)

---

## 🔄 Visão Geral e Fluxo de Dados

O sistema funciona como um pipeline integrado via memória de sessão (`st.session_state`). A planilha higienizada na primeira etapa é transferida automaticamente para as abas seguintes, mantendo indicadores e filtros de culturas sincronizados. Caso o usuário deseje, cada módulo também permite o upload independente de arquivos `.xlsx`.

```mermaid
flowchart LR
    A[1. Ajuste de Planilhas] --> B[2. Cruzamento IBGE / Clima]
    B --> C[3. Mapa de Amostras]
    C --> D[4. Cálculo de NCs]
    D --> E[5. Equações de NC]
    E --> F[6. Cálculo da Sigmoide]
```

---

## ⚙️ Funcionalidades do Sistema

1. **Ajuste de Planilhas:**
   - Padronização automática dos nomes das colunas (letras minúsculas e remoção de espaços nas extremidades).
   - Correção de problemas de codificação de caracteres (`UTF-8` / `Latin-1`) e formatação de nomes próprios.
   - Correção de separadores decimais para valores numéricos exportados sem vírgula ($\ge 1000$).
   - Validação física automática para variáveis de textura (`argila`, `silte`, `areia`), bloqueando valores fora do intervalo $[0, 100]$.

2. **Adicionar Novas Informações:**
   - Cruzamento inteligente da planilha do usuário com a base mestre nacional (`Municipios_Brasil.xlsx`) utilizando o código IBGE de 7 dígitos.
   - Preenchimento apenas de células vazias em colunas já existentes (sem duplicar cabeçalhos) e importação de novas colunas ambientais.
   - Imputação automática de dados ausentes de `altitude`, `tma` (Temperatura Média Anual) e `pma` (Precipitação Média Anual) pela média estadual (com fallback para a média geral), sinalizando as linhas imputadas.
   - Editor administrativo integrado (`st.data_editor`) para visualizar, editar, criar/excluir colunas na base mestre e sincronizar as alterações diretamente com o repositório GitHub.

3. **Mapa de Amostras:**
   - Plotagem geoespacial interativa sobre OpenStreetMap agregada por coordenadas (`latitude` e `longitude`).
   - Filtros dinâmicos por cultura, intervalos de datas, faixas contínuas (sliders) e variáveis categóricas.

4. **Cálculo de NCs (Níveis Críticos):**
   - Estratificação adaptativa baseada em uma variável explicativa (ex.: `argila`), garantindo um número mínimo de amostras ($n_{\min}$) por classe e fundindo classes residuais.
   - Cálculo simultâneo dos Níveis Críticos **Empírico** (quantil amostral) e **Lognormal** para múltiplos indicadores, acompanhado de gráfico comparativo interativo.

5. **Estruturação das Equações de NC:**
   - Editor de expressões algébricas por indicador com validação sintática em tempo real e lista de funções matemáticas permitidas.

6. **Cálculo da Sigmoide:**
   - Simuladores interativos individuais para testar o comportamento da curva de qualidade ($0$ a $1$) conforme parâmetros ambientais e analíticos.
   - Processamento em lote de todas as linhas da planilha e exportação dos resultados em `.xlsx`.

---

## 📁 Estrutura do Repositório

```text
bioanalise-solo-app/
├── .streamlit/
│   └── secrets.exemplo.toml   # Modelo de configuração de senhas e credenciais da API do GitHub
├── .gitignore                 # Impede o envio de arquivos sensíveis (.streamlit/secrets.toml) ao Git
├── Municipios_Brasil.xlsx     # Base mestre nacional (IBGE, coordenadas, clima e altitude)
├── README.md                  # Documentação completa do projeto
├── analise_solo.py            # Código-fonte principal da aplicação Streamlit
└── requirements.txt           # Lista de dependências Python do projeto
```

---

## 📊 Padrão das Planilhas de Entrada

Os arquivos carregados na aplicação devem estar no formato **Excel (`.xlsx`)**.

| Coluna (Padrão) | Tipo | Obrigatória? | Finalidade no Sistema |
| :--- | :--- | :--- | :--- |
| `cod_ibge` | Inteiro (7 dígitos) | Para cruzamento | Chave de junção com `Municipios_Brasil.xlsx` |
| `cultura` | Texto | Opcional | Habilita filtros sincronizados por cultura nas abas de análise |
| `argila`, `silte`, `areia` | Numérico ($0$ a $100$) | Conforme análise | Estratificação de classes, preditoras de equações e validação física |
| `latitude`, `longitude` | Numérico (Decimal) | Para o mapa | Plotagem no Mapa de Amostras (obtidas no cruzamento IBGE se ausentes) |
| `altitude`, `tma`, `pma` | Numérico | Para equações | Variáveis topográficas/climáticas importadas da base mestre |
| Indicadores (ex.: `beta`, `aril`, `mos`) | Numérico | Sim (ao menos 1) | Variáveis-alvo para cálculo de NCs e pontuação pela Sigmoide |

---

## 💻 Como Executar Localmente

1. **Clone o repositório:**
   ```bash
   git clone [https://github.com/bioanalise-solo/bioanalise-solo-app.git](https://github.com/bioanalise-solo/bioanalise-solo-app.git)
   cd bioanalise-solo-app
   ```

2. **Crie um ambiente virtual e instale as dependências:**
   ```bash
   python -m venv venv

   # No Linux/macOS:
   source venv/bin/activate

   # No Windows:
   venv\Scripts\activate

   pip install -r requirements.txt
   ```

3. **Configure as credenciais de acesso (Secrets):**
   Copie o arquivo modelo para criar o arquivo ativo de segredos (que é ignorado pelo Git):
   ```bash
   cp .streamlit/secrets.exemplo.toml .streamlit/secrets.toml
   ```
   Abra o arquivo `.streamlit/secrets.toml` e defina pelo menos um usuário e senha na seção `[senhas]`.

4. **Inicie a aplicação:**
   ```bash
   streamlit run analise_solo.py
   ```

---

## ☁️ Deploy e Configuração de Secrets

Para hospedar a aplicação gratuitamente no **Streamlit Community Cloud**:

1. Conecte o repositório `bioanalise-solo/bioanalise-solo-app` e defina `analise_solo.py` como arquivo principal (*Main file path*).
2. No painel administrativo do aplicativo, acesse **Settings > Secrets** e insira a configuração no formato TOML:

```toml
[senhas]
admin = "sua_senha_institucional"
pesquisador = "outra_senha_segura"

# Opcional: habilita a atualização permanente de Municipios_Brasil.xlsx no GitHub
GITHUB_TOKEN = "ghp_seu_personal_access_token"
GITHUB_REPO = "bioanalise-solo/bioanalise-solo-app"
GITHUB_BRANCH = "main"
GITHUB_FILE_PATH = "Municipios_Brasil.xlsx"
```

> **Nota sobre Governança:** Caso utilize a sincronização automática com o GitHub, recomenda-se gerar o `GITHUB_TOKEN` a partir de uma conta de serviço/bot institucional para que os commits automáticos na base mestre não fiquem vinculados a perfis pessoais.

---

## 🛠️ Arquitetura Técnica e Formulação Matemática

### 1. Gerenciamento de Estado (`st.session_state`)
As principais chaves compartilhadas entre as abas são:
- `autenticado` / `usuario_logado`: controlam o acesso institucional antes da renderização das telas.
- `df_limpo`: armazena o `DataFrame` ativo higienizado/enriquecido que alimenta as etapas seguintes.
- `indicadores_ativos` / `culturas_ativas`: mantêm a seleção de indicadores e culturas sincronizada entre as abas.
- `equacoes_construidas` / `vars_preditoras`: armazenam o dicionário `{indicador: formula}` validado e as variáveis ambientais escolhidas.
- `df_clima_rascunho` / `editor_versao`: gerenciam a edição em memória da base `Municipios_Brasil.xlsx`.

### 2. Regras de Higienização e Imputação
- **Trava de Textura:** Colunas contendo `argila`, `silte` ou `areia` têm valores $< 0$ ou $> 100$ convertidos para `NaN` (`aplicar_trava_textura_0_100`).
- **Correção Decimal ($\ge 1000$):** Valores inteiros elevados provenientes de exportações sem vírgula recebem separador decimal conforme a ordem de grandeza (ex.: `1234` $\rightarrow$ `1,234`; `12345` $\rightarrow$ `12,345`; `123456` $\rightarrow$ `123,456`).
- **Imputação Climática/Topográfica:** Valores ausentes em `altitude`, `tma` ou `pma` são preenchidos pela média da respectiva unidade federativa (`sigla_estado`) e, na ausência desta, pela média global da amostra, gerando colunas indicadoras `{variavel}_imputada`.

### 3. Estratificação Adaptativa e Cálculo de NCs
- Partindo de $a_j = \lfloor \min(x) / h \rfloor \cdot h$, cada classe $[L_{\inf}, L_{\sup})$ expande sua largura em múltiplos de $h$ ($k \cdot h$) até atingir o mínimo de $n_{\min}$ amostras ou alcançar $\max(x)$. Se a última classe possuir contagem $< n_{\min}$, ela é fundida à classe anterior.
- Para cada indicador com valores estritamente positivos ($x > 0$) e percentil $p \in (0, 1)$:
  - **NC Empírico:** Quantil amostral `vals.quantile(p)`.
  - **NC Lognormal:** Calculado quando há $\ge 5$ observações válidas, utilizando $\mu = \text{média}(\ln(x))$, $\sigma = \text{desvio\_padrão}(\ln(x), \text{ddof}=1)$ e $z_p = \Phi^{-1}(p)$:
    $$\text{NC}_{\text{lognormal}} = \exp(\mu + z_p \cdot \sigma)$$

### 4. Parametrização e Curva Sigmoide
A partir do $\text{NC}$ estimado pela equação do usuário para cada linha:
1. **Parâmetro $B'$:** Obtido numericamente pelo método de Brent (`scipy.optimize.root_scalar`, `method='brentq'`) no intervalo $[0.001 \cdot \text{NC},\; 0.999 \cdot \text{NC}]$ resolvendo:
   $$\left(\frac{B}{\text{NC}}\right)^{2.5 \left(1 + \frac{\text{NC}}{B}\right)} - 0.25 = 0$$
2. **Parâmetro $S$:** Calculado por $S = \frac{1.25}{B'}$.
3. **Pontuação de Qualidade ($y \in [0, 1]$):** Para um valor analítico $x > 0$:
   $$y(x) = \text{clip}\left(\frac{1}{1 + \left(\frac{B'}{x}\right)^{2 S (B' + x)}},\; 0.0,\; 1.0\right)$$

### 5. Segurança na Avaliação de Fórmulas
Antes da execução vetorizada em `avaliar_formula()`, a função `validar_formula()` aplica expressões regulares para bloquear acesso a atributos (`.`), limitar o comprimento a 500 caracteres e restringir chamadas apenas às variáveis selecionadas, constantes (`pi`, `e`) e funções matemáticas autorizadas em `MAPA_FUNCOES` (`log`, `ln`, `log10`, `log2`, `exp`, `sqrt`, `abs`, `sin`, `cos`, `tan`).

---

## 🔧 Guia Rápido para Manutenção e Extensão

- **Adicionar indicadores sugeridos automaticamente:** Atualize a lista de termos na função `renderizar_seletor_indicadores_generico()` e na aba `Ajuste de Planilhas`.
- **Incluir novas funções matemáticas no editor:** Adicione o par `'nome': np.funcao` no dicionário global `MAPA_FUNCOES`.
- **Ajustar passos padrão de classe ($h$):** Edite as regras de `default_h` na aba `Cálculo de NCs`.
