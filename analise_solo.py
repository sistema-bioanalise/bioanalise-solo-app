import base64
import inspect
import io
import json
import os
import re
import urllib.error
import urllib.request
import warnings
import numpy as np
import pandas as pd
import scipy.stats as stats
import scipy.optimize as optimize
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st

# Configuração global da página do Streamlit, definindo título, ícone e permitindo uso de toda a largura da tela.
st.set_page_config(
    page_title='Sistema de Bioanálise de Solo', page_icon='🌱', layout='wide'
)

# Injeção de CSS customizado para estilizar os botões de rádio laterais e os "badges" visuais, 
# proporcionando uma interface de usuário mais moderna e amigável que o padrão do Streamlit.
st.markdown(
    """
    <style>
    div[role="radiogroup"] > div label > div:first-child { display: none !important; }
    div[role="radiogroup"] > div label {
        background-color: transparent !important; padding: 12px 15px !important;
        margin-bottom: 8px !important; border-radius: 6px !important;
        border: 1px solid rgba(255, 255, 255, 0.2) !important; cursor: pointer !important;
        width: 100% !important; display: flex !important; align-items: center !important;
        justify-content: center !important; transition: all 0.2s ease-in-out !important;
    }
    div[role="radiogroup"] > div label:hover {
        background-color: rgba(255, 255, 255, 0.08) !important; border-color: rgba(255, 255, 255, 0.5) !important;
    }
    div[role="radiogroup"] > div label:active { transform: scale(0.96) !important; }
    div[role="radiogroup"] > div label[data-checked="true"],
    div[role="radiogroup"] > div label[aria-checked="true"],
    div[role="radiogroup"] > div label:has(input:checked) {
        background-color: rgba(0, 0, 0, 0.25) !important; border-left: 5px solid #4CAF50 !important;
        border-color: rgba(255, 255, 255, 0.2) !important;
    }
    div[role="radiogroup"] > div label p { margin: 0 !important; font-weight: bold !important; color: inherit !important; }
    .badge-container {
        padding: 10px 14px; border-radius: 8px; background-color: rgba(76, 175, 80, 0.08);
        border: 1px solid rgba(76, 175, 80, 0.3); margin-bottom: 14px;
    }
    .badge-item {
        display: inline-block; padding: 3px 10px; margin: 3px 4px 3px 0;
        border-radius: 12px; font-size: 0.85em; font-weight: 600;
        background-color: #2e7d32; color: white;
    }
    .badge-ind {
        display: inline-block; padding: 3px 10px; margin: 3px 4px 3px 0;
        border-radius: 12px; font-size: 0.85em; font-weight: 600;
        background-color: #1f77b4; color: white;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Função auxiliar de segurança: Lê as credenciais armazenadas na nuvem (ou no arquivo secrets.toml local)
# e as transforma em um dicionário para validar quem pode entrar no sistema.
def obter_dicionario_senhas():
    try:
        if "senhas" in st.secrets:
            bloco = dict(st.secrets["senhas"])
            return {str(k).strip().lower(): str(v).strip() for k, v in bloco.items()}

        chaves_reservadas = {"github_token", "github_repo", "github_branch", "github_file_path"}
        dicionario_direto = {}
        for k, v in st.secrets.items():
            if str(k).strip().lower() not in chaves_reservadas and isinstance(v, (str, int, float)):
                dicionario_direto[str(k).strip().lower()] = str(v).strip()
        return dicionario_direto
    except Exception:
        return {}

# Controla o painel de Login. Impede que o restante da aplicação seja renderizado se o usuário
# não estiver com a flag 'autenticado' ativa no st.session_state (memória da sessão).
def verificar_login():
    if st.session_state.get("autenticado", False):
        return True

    st.title("🔒 Acesso ao Sistema de Bioanálise de Solo")
    st.write("Insira as suas credenciais institucionais para aceder à plataforma.")

    mapa_senhas = obter_dicionario_senhas()

    if not mapa_senhas:
        st.error(
            "⚠️ **Nenhuma senha configurada nos Secrets!**\n\n"
            "Configure o ficheiro `.streamlit/secrets.toml` ou a aba **Settings -> Secrets** com:\n"
            "```toml\n[senhas]\nadmin = \"SenhaSegura123!\"\n```"
        )
        return False

    col1, _ = st.columns([1, 1.5])
    with col1:
        with st.form("formulario_login", clear_on_submit=False):
            usuario_input = st.text_input("Utilizador")
            senha_input = st.text_input("Palavra-passe", type="password")
            submetido = st.form_submit_button("Entrar no Sistema", type="primary")

            if submetido:
                usr_limpo = usuario_input.strip().lower()
                snh_limpa = senha_input.strip()

                if not usr_limpo or not snh_limpa:
                    st.warning("⚠️ Preencha o utilizador e a palavra-passe.")
                elif usr_limpo not in mapa_senhas:
                    st.error(f"❌ Utilizador **'{usuario_input.strip()}'** não encontrado.")
                elif snh_limpa != mapa_senhas[usr_limpo]:
                    st.error("❌ Palavra-passe incorreta.")
                else:
                    st.session_state["autenticado"] = True
                    st.session_state["usuario_logado"] = usuario_input.strip()
                    st.rerun()

    return False

# Interrompe a execução do script caso o usuário não esteja logado.
if not verificar_login():
    st.stop()

# Construção do Menu Lateral (Sidebar). Aqui o usuário seleciona em qual ferramenta da plataforma quer navegar.
st.sidebar.title('🌱 Navegação')
st.sidebar.caption(f"👤 Conta ativa: **{st.session_state.get('usuario_logado', 'Institucional')}**")

pagina_selecionada = st.sidebar.radio(
    'Selecione a funcionalidade:',
    ['Ajuste de Planilhas', 'Adicionar Novas Informações', 'Mapa de Amostras', 'Cálculo de NCs',
     'Estruturação das Equações de NC', 'Cálculo da Sigmoide']
)

# Função para resetar os dados temporários do usuário quando ele decidir recomeçar do zero.
def _limpar_sessao():
    chaves_limpar = [
        'df_limpo', 'df_nc_final', 'var_grafico', 'ajuste_resultado',
        'enriquecido_resultado', 'sig_resultado', 'equacoes_construidas',
        'vars_preditoras', 'df_clima_rascunho', 'editor_versao',
        'indicadores_ativos', 'culturas_ativas', 'cols_ajuste_sel', 'perc_nc_salvo'
    ]
    for chave in chaves_limpar:
        st.session_state.pop(chave, None)

# Função de log-off que, além de limpar dados, reseta o estado de autenticação.
def _fazer_logout():
    _limpar_sessao()
    st.session_state.pop("autenticado", None)
    st.session_state.pop("usuario_logado", None)

st.sidebar.divider()
st.sidebar.button('🗑️ Limpar dados da sessão', on_click=_limpar_sessao)
st.sidebar.button('🚪 Sair (Logout)', on_click=_fazer_logout)

st.sidebar.divider()
st.sidebar.markdown(
    """
    <div style="text-align: center; color: gray; font-size: 0.85em; padding-top: 10px;">
        ⚙️ <b>Plataforma de Bioanálise de Solo</b><br>
        Ambiente Institucional Independente
    </div>
    """,
    unsafe_allow_html=True
)

CAMINHO_BASE_MESTRE = 'Municipios_Brasil.xlsx'
MIME_XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

# Armazena em cache (para performance) a leitura da base nacional de municípios. 
# Evita lentidão sempre que a página for recarregada.
@st.cache_data
def carregar_base_climatica():
    if os.path.exists(CAMINHO_BASE_MESTRE):
        return pd.read_excel(CAMINHO_BASE_MESTRE)
    return None

# Módulo de integração com GitHub: permite que alterações na Base Mestre feitas pela interface 
# sejam salvas remotamente (via API) de forma transparente para manter a aplicação atualizada.
def sincronizar_com_github(conteudo_bytes, mensagem_commit="Atualiza Municipios_Brasil.xlsx via App"):
    try:
        segredos = st.secrets
        token = segredos.get("GITHUB_TOKEN", "")
        repo = segredos.get("GITHUB_REPO", "")
        branch = segredos.get("GITHUB_BRANCH", "main")
        caminho_remoto = segredos.get("GITHUB_FILE_PATH", CAMINHO_BASE_MESTRE)
    except Exception:
        return False, "Sincronização GitHub não configurada (salvo no servidor local)."

    if not token or not repo:
        return False, "Sincronização GitHub não configurada (salvo no servidor local)."

    url_api = f"https://api.github.com/repos/{repo}/contents/{caminho_remoto}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "Streamlit-Bioanalise-Solo"
    }

    sha_atual = None
    req_get = urllib.request.Request(f"{url_api}?ref={branch}", headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req_get, timeout=15) as resp:
            dados_atuais = json.loads(resp.read().decode("utf-8"))
            sha_atual = dados_atuais.get("sha")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            return False, f"Erro ao consultar GitHub (HTTP {e.code})."
    except Exception as e:
        return False, f"Falha de ligação ao GitHub: {e}"

    payload = {
        "message": mensagem_commit,
        "content": base64.b64encode(conteudo_bytes).decode("utf-8"),
        "branch": branch
    }
    if sha_atual:
        payload["sha"] = sha_atual

    dados_json = json.dumps(payload).encode("utf-8")
    req_put = urllib.request.Request(url_api, data=dados_json, headers=headers, method="PUT")
    req_put.add_header("Content-Type", "application/json")

    try:
        with urllib.request.urlopen(req_put, timeout=20) as resp:
            if resp.status in (200, 201):
                return True, "Sincronizado permanentemente com o repositório GitHub!"
            return False, f"Resposta inesperada do GitHub (Status {resp.status})."
    except Exception as e:
        return False, f"Erro ao gravar no GitHub: {e}"

# Salva localmente a base editada e chama a sincronização com o GitHub.
def salvar_base_mestre_permanente(df_novo):
    excel_bytes = gerar_excel_bytes(df_novo)
    with open(CAMINHO_BASE_MESTRE, "wb") as f:
        f.write(excel_bytes)

    carregar_base_climatica.clear()
    ok_git, msg_git = sincronizar_com_github(excel_bytes)
    return ok_git, msg_git

# Identifica se uma coluna da planilha contém dados de textura de solo (que fisicamente não podem passar de 100%).
def eh_variavel_textura(nome_col):
    nome_limpo = str(nome_col).strip().lower()
    return any(termo in nome_limpo for termo in ['argila', 'silte', 'areia'])

# Percorre as colunas do arquivo do usuário e anula dados de textura que sejam negativos ou maiores que 100.
def aplicar_trava_textura_0_100(df):
    df_out = df.copy()
    avisos = []
    for col in df_out.columns:
        if eh_variavel_textura(col):
            serie_num = pd.to_numeric(df_out[col].astype(str).str.replace(',', '.'), errors='coerce')
            invalido = serie_num.notna() & (~serie_num.between(0.0, 100.0))
            qtd_inv = int(invalido.sum())
            if qtd_inv > 0:
                df_out.loc[invalido, col] = np.nan
                avisos.append(f"Coluna '{col}': {qtd_inv} valor(es) fora do intervalo permitido (0 a 100) foram bloqueados.")
    return df_out, avisos

# Exibe visualmente ao usuário (via CSS inserido no topo) os filtros ativos de indicadores e culturas no momento.
def exibir_painel_visual_sincronizacao(indicadores_lista, culturas_lista):
    ind_html = "".join([f'<span class="badge-ind">📊 {i}</span>' for i in indicadores_lista]) if indicadores_lista else '<span style="color:gray;">Nenhum indicador selecionado</span>'
    cult_html = "".join([f'<span class="badge-item">🌾 {c}</span>' for c in culturas_lista]) if culturas_lista else '<span class="badge-item">🌾 TODAS AS CULTURAS</span>'

    st.markdown(
        f"""
        <div class="badge-container">
            <div><b>🔗 Indicadores Sincronizados Ativos:</b> {ind_html}</div>
            <div style="margin-top:6px;"><b>🌱 Filtro de Culturas Ativo:</b> {cult_html}</div>
        </div>
        """,
        unsafe_allow_html=True
    )

# Cria um seletor múltiplo (dropdown) garantindo que as escolhas fiquem salvas na sessão (st.session_state) 
# e sincronizadas automaticamente entre as abas diferentes.
def renderizar_seletor_indicadores_generico(colunas_disponiveis, sufixo_key):
    atuais = [c for c in st.session_state.get('indicadores_ativos', []) if c in colunas_disponiveis]
    if not atuais:
        atuais = [c for c in colunas_disponiveis if any(k in c for k in ['beta', 'aril', 'materia_organica', 'mos'])]

    escolhidos = st.multiselect(
        "Selecione os indicadores que deseja utilizar (sincronizados entre abas):",
        options=colunas_disponiveis,
        default=atuais,
        key=f"multi_ind_{sufixo_key}"
    )
    st.session_state['indicadores_ativos'] = escolhidos
    return escolhidos

# Cria o seletor focado estritamente na coluna de 'cultura' da planilha, compartilhando o estado com outras abas.
def renderizar_filtro_culturas_sincronizado(df_ref, sufixo_key):
    col_cultura = next((c for c in df_ref.columns if str(c).strip().lower() == 'cultura'), None)
    if not col_cultura:
        st.info("Coluna 'cultura' não encontrada na planilha atual.")
        return None, []

    culturas_disp = sorted(df_ref[col_cultura].dropna().astype(str).unique().tolist())
    cult_salvas = [c for c in st.session_state.get('culturas_ativas', []) if c in culturas_disp]

    selecionadas = st.multiselect(
        "🌾 Selecione as culturas (deixe vazio para considerar TODAS):",
        options=culturas_disp,
        default=cult_salvas,
        key=f"multi_cult_{sufixo_key}"
    )
    st.session_state['culturas_ativas'] = selecionadas
    return col_cultura, selecionadas

# Tenta ler strings de texto como formato de data para habilitar filtros de tempo (calendário) no mapa.
def tentar_converter_datas(serie):
    if pd.api.types.is_datetime64_any_dtype(serie):
        return serie, True

    amostra = serie.dropna().astype(str).str.strip()
    if len(amostra) == 0:
        return serie, False

    padrao_data = re.compile(r"^(\d{1,4}[/-]\d{1,2}[/-]\d{1,4}|\d{4}-\d{2}-\d{2})")
    proporcao_padrao = amostra.apply(lambda x: bool(padrao_data.match(x))).mean()
    if proporcao_padrao < 0.6:
        return serie, False

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            dt_serie = pd.to_datetime(serie, format='mixed', dayfirst=True, errors='coerce')
        except TypeError:
            dt_serie = pd.to_datetime(serie, dayfirst=True, errors='coerce')

    taxa_sucesso = dt_serie.notna().sum() / max(len(amostra), 1)
    return (dt_serie, True) if taxa_sucesso >= 0.6 else (serie, False)

_RE_SAO = re.compile(r"\b(?:S'O|S'o|SAO|Sao|SO|So)\b(?=\s)")

# Higieniza textos provenientes do Excel que podem vir com erros de decodificação (caracteres estranhos/UTF-8) 
# e padroniza as iniciais de nomes próprios.
def corrigir_textos_utf8(valor):
    if pd.isna(valor) or not isinstance(valor, str):
        return valor
    texto = " ".join(valor.split())
    try:
        texto = texto.encode('latin1').decode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass

    texto = _RE_SAO.sub("São", texto)
    correcoes = {
        "EspRito": "Espírito", "Esp'rito": "Espírito", "Esprito": "Espírito", "ESPIRITO": "Espírito",
        "Espirito": "Espírito",
        "Ã£": "ã", "Ã©": "é", "Ã­": "í", "Ã³": "ó", "Ãº": "ú", "Ã§": "ç", "Ãµ": "õ",
        "Ã¡": "á", "Ã¢": "â", "Ãª": "ê", "Ã´": "ô"
    }
    for errado, certo in correcoes.items():
        texto = texto.replace(errado, certo)

    preposicoes = ['de', 'do', 'da', 'dos', 'das', 'e', 'em']
    palavras = texto.split()
    palavras_title = [
        p.lower() if (p.lower() in preposicoes and i > 0) else p.capitalize()
        for i, p in enumerate(palavras)
    ]
    return " ".join(palavras_title)

# Trata casos em que números altos foram interpretados pelo sistema como decimais (ex: 2000 lido como 2.0).
# Garante que os números grandes mantenham a vírgula como separador correto da escala.
def corrigir_e_inserir_virgula(valor):
    if pd.isna(valor):
        return np.nan
    try:
        num_float = float(str(valor).replace(',', '.'))
    except ValueError:
        return str(valor)

    if not np.isfinite(num_float):
        return str(valor)

    if num_float >= 1000:
        texto_puro = str(int(np.round(num_float)))
        if len(texto_puro) == 5:
            return texto_puro[:2] + ',' + texto_puro[2:]
        elif len(texto_puro) == 4:
            return texto_puro[:1] + ',' + texto_puro[1:]
        elif len(texto_puro) >= 6:
            return texto_puro[:3] + ',' + texto_puro[3:]

    texto_normal = str(valor).strip()
    if texto_normal.endswith('.0'):
        texto_normal = texto_normal[:-2]
    return texto_normal.replace('.', ',')

# Utiliza as ferramentas estatísticas do Scipy para calcular o Nível Crítico (NC) 
# pressupondo uma distribuição Log-Normal para aquele grupo de dados de solo.
def calcular_nc_lognormal(serie, percentil_decimal=0.80):
    dados_validos = pd.to_numeric(serie.astype(str).str.replace(',', '.'), errors='coerce').dropna()
    dados_validos = dados_validos[dados_validos > 0]
    if len(dados_validos) < 5:
        return np.nan
    log_dados = np.log(dados_validos)
    mu = np.mean(log_dados)
    sigma = np.std(log_dados, ddof=1)
    z_score = stats.norm.ppf(percentil_decimal)
    return np.exp(mu + z_score * sigma)

# Resolve a equação matemática (buscando a raiz 'root') para encontrar o parâmetro B',
# necessário posteriormente para definir a inclinação da curva Sigmoide na avaliação do solo.
def resolver_b_linha(nc):
    if pd.isna(nc) or nc <= 0:
        return np.nan

    def eq(B):
        if B <= 0 or B >= nc:
            return 1e9
        return (B / nc) ** (2.5 * (1 + nc / B)) - 0.25

    try:
        sol = optimize.root_scalar(eq, bracket=[0.001 * nc, 0.999 * nc], method='brentq')
        return sol.root
    except Exception:
        return np.nan

# Aplica a fórmula matemática da Sigmoide clássica que traduz um valor medido (x) em 
# uma pontuação qualitativa entre 0 e 1, usando os parâmetros (B) e (S) gerados antes.
def aplicar_sigmoide(x, B, S):
    if pd.isna(x) or pd.isna(B) or pd.isna(S):
        return np.nan
    if x <= 0:
        return 0.0
    return float(np.clip(1.0 / (1.0 + ((B / x) ** (2 * S * (B + x)))), 0.0, 1.0))

# Transforma um DataFrame em um objeto em memória (Bytes) estruturado como arquivo .xlsx,
# fundamental para permitir que o usuário baixe planilhas geradas via botões de download.
def gerar_excel_bytes(df):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    return buffer.getvalue()

# Formata o limite inferior e superior de uma classe em um texto organizado (Ex: "10.0 - <20.0").
def rotulo_classe(lim_inf, lim_sup):
    def f(v):
        s = f"{float(v):.4f}".rstrip('0')
        return s + '0' if s.endswith('.') else s
    return f"{f(lim_inf)}-<{f(lim_sup)}"

# Dicionário de proteção que define quais funções matemáticas complexas o usuário
# é autorizado a escrever livremente na hora de construir as fórmulas nas telas do sistema.
MAPA_FUNCOES = {
    'log': np.log, 'ln': np.log, 'log10': np.log10, 'log2': np.log2,
    'exp': np.exp, 'sqrt': np.sqrt, 'abs': np.abs,
    'sin': np.sin, 'cos': np.cos, 'tan': np.tan,
}
CONSTANTES_MATEMATICAS = {'pi': np.pi, 'e': np.e}
FUNCOES_PERMITIDAS = set(MAPA_FUNCOES.keys())

# Realiza uma análise de segurança na string (fórmula) digitada pelo usuário, impedindo 
# a injeção de código perigoso ou chamadas a variáveis/funções desconhecidas.
def validar_formula(formula, variaveis_permitidas):
    f = (formula or '').strip()
    if not f:
        return False, 'Fórmula vazia.'
    if len(f) > 500:
        return False, 'Fórmula muito longa (máx. 500 caracteres).'
    if f.count('(') != f.count(')'):
        return False, 'Os parênteses não estão balanceados. Verifique se fechou todos os "(" com ")".'
    if not re.fullmatch(r"[\w\s\.\+\-\*/\(\),]+", f):
        return False, "A fórmula contém caracteres inválidos."
    if re.search(r"\.\s*[^\W\d]", f):
        return False, 'Acesso a atributos não é permitido. Use ponto apenas em decimais (ex: 3.14).'

    permitidas = set(variaveis_permitidas) | set(CONSTANTES_MATEMATICAS.keys())
    for m in re.finditer(r"(?<![\w.])([^\W\d]\w*)(\s*\()?", f):
        nome, chamada = m.group(1), m.group(2)
        if chamada:
            if nome not in FUNCOES_PERMITIDAS:
                return False, f"Função '{nome}()' não reconhecida. Permitidas: {', '.join(sorted(FUNCOES_PERMITIDAS))}."
        elif nome not in permitidas:
            return False, f"A variável '{nome}' não está entre as variáveis ambientais selecionadas."
    return True, ''

# Recebe a base de dados em conjunto com uma fórmula segura validadada anteriormente. 
# Executa a operação linha a linha de forma rápida (vetorizada) ignorando erros de divisão por zero.
def avaliar_formula(df, formula):
    ambiente_seguro = {}
    ambiente_seguro.update(MAPA_FUNCOES)
    ambiente_seguro.update(CONSTANTES_MATEMATICAS)
    for col in df.columns:
        ambiente_seguro[col] = df[col]

    with np.errstate(divide='ignore', invalid='ignore', over='ignore'):
        resultado = eval(formula, {"__builtins__": {}}, ambiente_seguro)

    resultado = pd.Series(resultado, index=df.index, dtype=float)
    return resultado.replace([np.inf, -np.inf], np.nan)

# Auxiliar visual do Streamlit que garante que tabelas (dataframes) e editores 
# utilizem a maior largura possível disponível na tela.
def _kw_largura(func):
    p = inspect.signature(func).parameters.get('width')
    if p is not None and p.default == 'stretch':
        return {'width': 'stretch'}
    return {'use_container_width': True}

KW_DF = _kw_largura(st.dataframe)
KW_PLOT = _kw_largura(st.plotly_chart)
KW_EDITOR = _kw_largura(st.data_editor)

# Tela de Entrada do Processo: Aba responsável por receber planilhas cruas, aplicar
# formatações iniciais e padronizar textos e valores (limpeza do usuário).
if pagina_selecionada == 'Ajuste de Planilhas':
    st.title('🛠️ Ajuste e Higienização de Planilhas')
    st.write(
        'Faça o upload da sua planilha Excel, selecione as colunas numéricas para ajuste de vírgulas e valide os limites físicos de textura (silte, areia e argila entre 0 e 100).'
    )

    arquivo_bruto = st.file_uploader('Carregar planilha despadronizada (.xlsx)', type=['xlsx'], key='uploader_ajuste')

    if arquivo_bruto is not None:
        df_carregado = pd.read_excel(arquivo_bruto)
        st.subheader('1. Pré-visualização dos Dados Brutos')
        st.dataframe(df_carregado.head(5), **KW_DF)

        colunas_brutas_norm = [str(c).strip().lower() for c in df_carregado.columns]

        st.subheader('2. Seleção das Colunas na Primeira Aba (Ajuste Numérico e Indicadores)')
        sugestoes_iniciais = [
            c for c in colunas_brutas_norm
            if any(ind in c for ind in ['beta', 'aril', 'materia_organica', 'mos', 'fosfatase', 'urease'])
        ]
        colunas_alvo_ajuste = st.multiselect(
            'Selecione as colunas numéricas/indicadores que devem passar pelo ajuste de vírgulas (regra >= 1000):',
            options=colunas_brutas_norm,
            default=st.session_state.get('cols_ajuste_sel', sugestoes_iniciais)
        )

        chave_arquivo = (arquivo_bruto.name, arquivo_bruto.size, tuple(colunas_alvo_ajuste))

        if st.button('Executar Correção de Textos e Vírgulas', type="primary"):
            with st.spinner('Aplicando padronização, validando limites de 0 a 100 e corrigindo separadores...'):
                df_limpo = df_carregado.copy()
                df_limpo.columns = df_limpo.columns.astype(str).str.strip().str.lower()

                st.session_state['cols_ajuste_sel'] = colunas_alvo_ajuste
                if colunas_alvo_ajuste:
                    st.session_state['indicadores_ativos'] = list(colunas_alvo_ajuste)

                colunas_de_texto = df_limpo.select_dtypes(include=['object', 'string']).columns
                for col in colunas_de_texto:
                    if col not in colunas_alvo_ajuste:
                        df_limpo[col] = df_limpo[col].apply(corrigir_textos_utf8)

                for col_alvo in colunas_alvo_ajuste:
                    if col_alvo in df_limpo.columns:
                        df_limpo[col_alvo] = df_limpo[col_alvo].apply(corrigir_e_inserir_virgula)

                df_limpo, avisos_textura = aplicar_trava_textura_0_100(df_limpo)

                st.session_state['df_limpo'] = df_limpo

                if len(colunas_alvo_ajuste) > 0:
                    msg = ('success', f"Limpeza concluída! Correção numérica aplicada em: {', '.join(colunas_alvo_ajuste)}.")
                else:
                    msg = ('info', 'Nenhuma coluna numérica selecionada. Apenas os textos foram higienizados (UTF-8).')

                st.session_state['ajuste_resultado'] = {
                    'arquivo': chave_arquivo, 'msg': msg, 'avisos_tex': avisos_textura,
                    'preview': df_limpo.head(5), 'excel': gerar_excel_bytes(df_limpo),
                }

        res_ajuste = st.session_state.get('ajuste_resultado')
        if res_ajuste is not None and res_ajuste['arquivo'] == chave_arquivo:
            tipo_msg, texto_msg = res_ajuste['msg']
            getattr(st, tipo_msg)(texto_msg)
            for av in res_ajuste.get('avisos_tex', []):
                st.warning(f"⚠️ {av}")
            st.subheader('3. Pré-visualização dos Dados Corrigidos')
            st.dataframe(res_ajuste['preview'], **KW_DF)
            st.download_button(
                '📥 Baixar Planilha Corrigida (.xlsx)',
                data=res_ajuste['excel'],
                file_name='PLANILHA_HIGIENIZADA.xlsx',
                mime=MIME_XLSX
            )

# Tela de Cruzamento de Dados: Utilizada para combinar a planilha do usuário com as 
# informações climáticas (PMA, TMA) e altitude já presentes na Base Mestre via Código IBGE.
elif pagina_selecionada == 'Adicionar Novas Informações':
    st.title('🌍 Adicionar Novas Informações (Cruzamento com Base Mestre)')
    st.write(
        'Cruze a sua planilha de solo com a base nacional `Municipios_Brasil.xlsx` para importar informações auxiliares ou preencher células vazias sem repetir colunas.'
    )

    df_clima_oficial = carregar_base_climatica()
    if 'df_clima_rascunho' not in st.session_state and df_clima_oficial is not None:
        st.session_state['df_clima_rascunho'] = df_clima_oficial.copy()
    if 'editor_versao' not in st.session_state:
        st.session_state['editor_versao'] = 0

    df_clima_ativo = st.session_state.get('df_clima_rascunho')

    st.subheader("1. Selecionar Planilha de Solo e Mapear Código IBGE")
    df_solo = None
    if 'df_limpo' in st.session_state:
        st.info("Utilizando a planilha tratada na aba 'Ajuste de Planilhas'.")
        df_solo = st.session_state['df_limpo'].copy()
    else:
        arquivo_solo = st.file_uploader('Faça o upload da sua Planilha de Solo (.xlsx)', type=['xlsx'])
        if arquivo_solo is not None:
            df_solo = pd.read_excel(arquivo_solo)
            df_solo.columns = df_solo.columns.astype(str).str.strip().str.lower()
            df_solo, _ = aplicar_trava_textura_0_100(df_solo)

    if df_solo is not None and df_clima_ativo is not None:
        colunas_solo = df_solo.columns.tolist()
        idx_ibge_solo = colunas_solo.index('cod_ibge') if 'cod_ibge' in colunas_solo else 0
        col_ibge_solo = st.selectbox(
            "Indique qual coluna na sua Planilha de Solo contém o Código IBGE (7 dígitos):",
            colunas_solo,
            index=idx_ibge_solo
        )

        if st.button("Cruzar Planilhas e Adicionar Dados", type="primary"):
            with st.spinner("Processando cruzamento inteligente pelo Código IBGE..."):
                mensagens = []
                df_clima = df_clima_ativo.copy()
                df_clima.columns = df_clima.columns.astype(str).str.strip().str.upper()

                col_ibge_clima = 'COD_IBGE' if 'COD_IBGE' in df_clima.columns else df_clima.columns[0]
                df_clima['chave_ibge_num'] = pd.to_numeric(df_clima[col_ibge_clima], errors='coerce')
                df_clima_unica = df_clima.drop_duplicates(subset=['chave_ibge_num']).copy()

                colunas_ignorar_mestre = {'chave_ibge_num', col_ibge_clima, 'ID_PAIS', 'ID_MUNICIPIO'}
                colunas_mestre_importar = [c for c in df_clima_unica.columns if c not in colunas_ignorar_mestre]

                df_solo_trab = df_solo.copy()
                df_solo_trab['chave_ibge_num'] = pd.to_numeric(df_solo_trab[col_ibge_solo], errors='coerce')

                mapa_temp_mestre = {c: f"__mestre_{c.lower()}" for c in colunas_mestre_importar}
                df_mestre_merge = df_clima_unica[['chave_ibge_num'] + colunas_mestre_importar].rename(columns=mapa_temp_mestre)

                df_enriquecido = pd.merge(
                    df_solo_trab, df_mestre_merge, on='chave_ibge_num', how='left', indicator='_merge_ibge'
                )

                n_total = len(df_enriquecido)
                n_casadas = int((df_enriquecido['_merge_ibge'] == 'both').sum())
                df_enriquecido = df_enriquecido.drop(columns=['_merge_ibge', 'chave_ibge_num'])

                if n_casadas == 0:
                    st.error("Nenhuma linha casou com a base mestre. Verifique se a coluna escolhida tem 7 dígitos.")
                    st.stop()

                taxa = n_casadas / n_total if n_total else 0.0
                mensagens.append(('success' if taxa >= 0.9 else 'warning', f"Casamento pelo código IBGE: {n_casadas} de {n_total} linhas ({taxa:.1%})."))

                mapa_cols_existentes = {str(c).strip().lower(): c for c in df_solo.columns}
                colunas_preenchidas = []
                colunas_adicionadas = []

                for col_mestre_upper in colunas_mestre_importar:
                    nome_lower = col_mestre_upper.lower()
                    col_temp = f"__mestre_{nome_lower}"

                    if nome_lower in mapa_cols_existentes:
                        col_orig = mapa_cols_existentes[nome_lower]
                        serie_orig = df_enriquecido[col_orig].replace(r'^\s*$', np.nan, regex=True)
                        vazios_antes = int(serie_orig.isna().sum())
                        df_enriquecido[col_orig] = serie_orig.combine_first(df_enriquecido[col_temp])
                        vazios_depois = int(df_enriquecido[col_orig].isna().sum())
                        preenchidos = vazios_antes - vazios_depois
                        if preenchidos > 0:
                            colunas_preenchidas.append(f"{col_orig} ({preenchidos} células)")
                        df_enriquecido = df_enriquecido.drop(columns=[col_temp])
                    else:
                        df_enriquecido = df_enriquecido.rename(columns={col_temp: nome_lower})
                        colunas_adicionadas.append(nome_lower)

                if colunas_preenchidas:
                    mensagens.append(('info', "Colunas já existentes que tiveram apenas células vazias preenchidas: " + ", ".join(colunas_preenchidas) + "."))
                if colunas_adicionadas:
                    mensagens.append(('success', "Novas colunas adicionadas: " + ", ".join(colunas_adicionadas) + "."))

                for col_vital in ['altitude', 'tma', 'pma']:
                    if col_vital in df_enriquecido.columns:
                        df_enriquecido[col_vital] = pd.to_numeric(
                            df_enriquecido[col_vital].astype(str).str.replace(',', '.'), errors='coerce'
                        )
                        ausentes = df_enriquecido[col_vital].isna()
                        if not ausentes.any():
                            continue
                        if 'sigla_estado' in df_enriquecido.columns:
                            df_enriquecido[col_vital] = df_enriquecido.groupby('sigla_estado')[col_vital].transform(
                                lambda x: x.fillna(x.mean())
                            )
                        df_enriquecido[col_vital] = df_enriquecido[col_vital].fillna(df_enriquecido[col_vital].mean())
                        df_enriquecido[f'{col_vital}_imputada'] = ausentes
                        mensagens.append(('warning', f"{col_vital.upper()}: {int(ausentes.sum())} linha(s) sem dado na base mestre foram preenchidas pela média."))

                if 'sigla_estado' in df_enriquecido.columns and 'sigla_estado' not in mapa_cols_existentes:
                    df_enriquecido = df_enriquecido.drop(columns=['sigla_estado'])

                if 'municipio' in df_enriquecido.columns:
                    df_enriquecido['municipio'] = df_enriquecido['municipio'].apply(corrigir_textos_utf8)

                df_enriquecido, _ = aplicar_trava_textura_0_100(df_enriquecido)

                st.session_state['df_limpo'] = df_enriquecido
                st.session_state['enriquecido_resultado'] = {
                    'mensagens': mensagens,
                    'preview': df_enriquecido.head(10),
                    'excel': gerar_excel_bytes(df_enriquecido),
                }

        res_enr = st.session_state.get('enriquecido_resultado')
        if res_enr is not None:
            for tipo_msg, texto_msg in res_enr['mensagens']:
                getattr(st, tipo_msg)(texto_msg)
            st.dataframe(res_enr['preview'], **KW_DF)
            st.download_button(
                '📥 Baixar Planilha com Novas Informações (.xlsx)',
                data=res_enr['excel'],
                file_name='PLANILHA_SOLO_ENRIQUECIDA.xlsx',
                mime=MIME_XLSX
            )

    st.divider()

    st.subheader("2. Gestão da Planilha Mestre Global (`Municipios_Brasil.xlsx`)")
    if df_clima_ativo is not None:
        st.caption(f"Base Mestre ativa com **{len(df_clima_ativo)}** municípios e **{len(df_clima_ativo.columns)}** colunas.")
    else:
        st.warning("⚠️ Ficheiro 'Municipios_Brasil.xlsx' não encontrado. Carregue uma planilha no painel abaixo.")

    with st.expander("🛠️ Visualizar, Editar Valores, Criar/Excluir Colunas na Planilha Mestre"):
        st.write("As alterações gravadas permanentemente ficarão disponíveis para todos os utilizadores.")

        upload_nova_base = st.file_uploader(
            "📤 Opcional: Substituir toda a Base Mestre por uma nova planilha Excel (.xlsx)",
            type=['xlsx'],
            key='uploader_base_mestre'
        )
        if upload_nova_base is not None:
            if st.button("Carregar Nova Planilha no Editor"):
                st.session_state['df_clima_rascunho'] = pd.read_excel(upload_nova_base)
                st.session_state['editor_versao'] += 1
                st.rerun()

        if df_clima_ativo is not None:
            st.divider()
            col_c1, col_c2 = st.columns(2)

            with col_c1:
                st.markdown("**➕ Criar Nova Coluna**")
                nome_nova_col = st.text_input("Nome da nova coluna (ex: BIOMA, RELEVO):", key="input_nova_col")
                tipo_valor_padrao = st.selectbox("Tipo de valor inicial:", ["Vazio (NaN)", "Número (0.0)", "Texto personalizado"])
                val_padrao_custom = "" if tipo_valor_padrao != "Texto personalizado" else st.text_input("Digite o texto inicial:")

                if st.button("Adicionar Coluna à Tabela"):
                    nome_limpo = nome_nova_col.strip().upper()
                    if not nome_limpo:
                        st.warning("Digite um nome válido para a coluna.")
                    elif nome_limpo in [str(c).upper() for c in df_clima_ativo.columns]:
                        st.warning(f"A coluna '{nome_limpo}' já existe.")
                    else:
                        if tipo_valor_padrao == "Vazio (NaN)":
                            df_clima_ativo[nome_limpo] = np.nan
                        elif tipo_valor_padrao == "Número (0.0)":
                            df_clima_ativo[nome_limpo] = 0.0
                        else:
                            df_clima_ativo[nome_limpo] = val_padrao_custom
                        st.session_state['df_clima_rascunho'] = df_clima_ativo
                        st.session_state['editor_versao'] += 1
                        st.rerun()

            with col_c2:
                st.markdown("**🗑️ Excluir Colunas Existentes**")
                cols_para_excluir = st.multiselect(
                    "Selecione as colunas que deseja remover:",
                    options=df_clima_ativo.columns.tolist(),
                    key="multiselect_excluir_cols"
                )
                if st.button("Remover Colunas Selecionadas"):
                    if cols_para_excluir:
                        df_clima_ativo = df_clima_ativo.drop(columns=cols_para_excluir)
                        st.session_state['df_clima_rascunho'] = df_clima_ativo
                        st.session_state['editor_versao'] += 1
                        st.rerun()

            st.divider()
            chave_dinamica_editor = f"editor_global_v{st.session_state['editor_versao']}"
            df_clima_editado_grid = st.data_editor(
                df_clima_ativo, num_rows="dynamic", key=chave_dinamica_editor, **KW_EDITOR
            )

            col_b1, col_b2, col_b3 = st.columns(3)
            with col_b1:
                if st.button("💾 Salvar Permanentemente para Todos os Usuários", type="primary"):
                    with st.spinner("Gravando alterações no servidor e sincronizando..."):
                        st.session_state['df_clima_rascunho'] = df_clima_editado_grid.copy()
                        ok_git, msg_git = salvar_base_mestre_permanente(df_clima_editado_grid)
                        st.success("✅ Planilha Mestre atualizada no servidor!")
                        if ok_git:
                            st.success(f"☁️ {msg_git}")
                        else:
                            st.info(f"ℹ️ {msg_git}")

            with col_b2:
                st.download_button(
                    label="📥 Baixar Planilha Mestre (.xlsx)",
                    data=gerar_excel_bytes(df_clima_editado_grid),
                    file_name="Municipios_Brasil.xlsx",
                    mime=MIME_XLSX
                )

            with col_b3:
                if st.button("🔄 Descartar Alterações Não Salvas"):
                    if df_clima_oficial is not None:
                        st.session_state['df_clima_rascunho'] = df_clima_oficial.copy()
                        st.session_state['editor_versao'] += 1
                        st.rerun()

# Tela de Exploração Geoespacial: Utiliza bibliotecas cartográficas para gerar
# um mapa dinâmico caso as amostras possuam informações de Latitude e Longitude.
elif pagina_selecionada == 'Mapa de Amostras':
    st.title('🗺️ Mapa de Distribuição das Amostras')
    st.write('Visualize a distribuição espacial das amostras, o nome do município e filtre por períodos de tempo, culturas ou faixas de valores.')

    df_mapa = None
    if 'df_limpo' in st.session_state:
        st.info("Utilizando a planilha processada nas etapas anteriores.")
        df_mapa = st.session_state['df_limpo'].copy()
    else:
        arquivo_mapa = st.file_uploader('Faça o upload de uma planilha contendo Latitude e Longitude (.xlsx)', type=['xlsx'])
        if arquivo_mapa is not None:
            df_temp = pd.read_excel(arquivo_mapa)
            df_temp.columns = df_temp.columns.astype(str).str.strip().str.lower()
            df_mapa = df_temp

    if df_mapa is not None:
        df_mapa, avisos_tex_mapa = aplicar_trava_textura_0_100(df_mapa)
        for av in avisos_tex_mapa:
            st.warning(f"⚠️ {av}")

        lat_col = next((c for c in df_mapa.columns if str(c).upper() in ['LATITUDE', 'LAT']), None)
        lon_col = next((c for c in df_mapa.columns if str(c).upper() in ['LONGITUDE', 'LON', 'LONG']), None)

        if lat_col is not None and lon_col is not None:
            df_mapa[lat_col] = pd.to_numeric(df_mapa[lat_col].astype(str).str.replace(',', '.'), errors='coerce')
            df_mapa[lon_col] = pd.to_numeric(df_mapa[lon_col].astype(str).str.replace(',', '.'), errors='coerce')

            df_plot = df_mapa.dropna(subset=[lat_col, lon_col]).copy()
            faixa_ok = df_plot[lat_col].between(-90, 90) & df_plot[lon_col].between(-180, 180)
            if (~faixa_ok).any():
                st.warning(f"{int((~faixa_ok).sum())} amostra(s) com coordenadas fora da faixa válida foram ignoradas.")
            df_plot = df_plot[faixa_ok].copy()

            st.subheader("🔎 Filtros do Mapa (Culturas, Período de Tempo e Faixas Contínuas)")
            col_f1, col_f2 = st.columns(2)

            col_cultura_mapa = next((c for c in df_plot.columns if str(c).strip().lower() == 'cultura'), None)
            with col_f1:
                if col_cultura_mapa is not None:
                    culturas_disp_mapa = sorted(df_plot[col_cultura_mapa].dropna().astype(str).unique().tolist())
                    culturas_sel_mapa = st.multiselect(
                        '🌾 Filtrar por Culturas (vazio = TODAS):',
                        options=culturas_disp_mapa,
                        default=[]
                    )
                    if len(culturas_sel_mapa) > 0:
                        df_plot = df_plot[df_plot[col_cultura_mapa].astype(str).isin(culturas_sel_mapa)].copy()

            colunas_candidatas_filtro = [
                c for c in df_plot.columns if c not in [lat_col, lon_col, col_cultura_mapa]
            ]
            cols_data_detectadas = [
                c for c in colunas_candidatas_filtro
                if any(k in str(c).lower() for k in ['data', 'date', 'periodo', 'período', 'coleta', 'epoca', 'época'])
                or tentar_converter_datas(df_plot[c])[1]
            ]

            with col_f2:
                filtros_extras_sel = st.multiselect(
                    '➕ Selecionar variáveis para filtro (Período de Tempo, Faixas Contínuas ou Categorias):',
                    options=colunas_candidatas_filtro,
                    default=cols_data_detectadas[:1]
                )

            if filtros_extras_sel:
                cols_din = st.columns(min(len(filtros_extras_sel), 3))
                for idx_f, col_f in enumerate(filtros_extras_sel):
                    with cols_din[idx_f % len(cols_din)]:
                        serie_dt, eh_data = tentar_converter_datas(df_plot[col_f])
                        if eh_data:
                            datas_validas = serie_dt.dropna()
                            if not datas_validas.empty:
                                d_min = datas_validas.min().date()
                                d_max = datas_validas.max().date()
                                intervalo_datas = st.date_input(
                                    f"📅 Período ({col_f}):",
                                    value=(d_min, d_max),
                                    min_value=d_min,
                                    max_value=d_max,
                                    key=f"filtro_data_{col_f}"
                                )
                                if isinstance(intervalo_datas, (tuple, list)) and len(intervalo_datas) == 2:
                                    ini = pd.Timestamp(intervalo_datas[0])
                                    fim = pd.Timestamp(intervalo_datas[1]) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
                                    df_plot = df_plot[serie_dt.between(ini, fim)].copy()
                            continue

                        serie_num = pd.to_numeric(df_plot[col_f].astype(str).str.replace(',', '.'), errors='coerce')
                        taxa_num = serie_num.notna().sum() / max(len(df_plot[col_f].dropna()), 1)

                        if taxa_num >= 0.7 and serie_num.nunique() > 1:
                            v_min_f = float(serie_num.min())
                            v_max_f = float(serie_num.max())
                            if eh_variavel_textura(col_f):
                                v_min_f = max(0.0, v_min_f)
                                v_max_f = min(100.0, v_max_f)
                            if v_min_f < v_max_f:
                                faixa_sel = st.slider(
                                    f"📏 Faixa Contínua ({col_f}):",
                                    min_value=v_min_f,
                                    max_value=v_max_f,
                                    value=(v_min_f, v_max_f),
                                    key=f"filtro_slider_{col_f}"
                                )
                                df_plot = df_plot[serie_num.between(faixa_sel[0], faixa_sel[1])].copy()
                        else:
                            opcoes_cat = sorted(df_plot[col_f].dropna().astype(str).unique().tolist())
                            cat_sel = st.multiselect(
                                f"🏷️ {col_f}:",
                                options=opcoes_cat,
                                default=[],
                                key=f"filtro_cat_{col_f}"
                            )
                            if cat_sel:
                                df_plot = df_plot[df_plot[col_f].astype(str).isin(cat_sel)].copy()

            st.divider()

            if len(df_plot) > 0:
                st.write(f"A exibir **{len(df_plot)}** amostras processadas no mapa.")

                df_plot['Quantidade de Amostras'] = 1
                df_plot['Quantidade de Amostras'] = df_plot.groupby([lat_col, lon_col])['Quantidade de Amostras'].transform('sum')

                col_mun_mapa = next(
                    (c for c in df_plot.columns if str(c).strip().lower() in ['municipio', 'município', 'cidade', 'nome_municipio']),
                    None
                )

                if col_mun_mapa is None:
                    col_ibge_m = next((c for c in df_plot.columns if 'ibge' in str(c).lower()), None)
                    df_mestre_m = carregar_base_climatica()
                    if col_ibge_m is not None and df_mestre_m is not None:
                        df_m_temp = df_mestre_m.copy()
                        df_m_temp.columns = df_m_temp.columns.astype(str).str.strip().str.upper()
                        if 'COD_IBGE' in df_m_temp.columns and 'MUNICIPIO' in df_m_temp.columns:
                            mapa_ibge_mun = dict(zip(
                                pd.to_numeric(df_m_temp['COD_IBGE'], errors='coerce'),
                                df_m_temp['MUNICIPIO'].apply(corrigir_textos_utf8)
                            ))
                            df_plot['municipio'] = pd.to_numeric(df_plot[col_ibge_m], errors='coerce').map(mapa_ibge_mun)
                            col_mun_mapa = 'municipio'

                indicadores_salvos = st.session_state.get('indicadores_ativos', st.session_state.get('cols_ajuste_sel', []))
                candidatos_hover = ['argila', 'silte', 'areia', 'altitude', 'tma', 'pma'] + list(indicadores_salvos)
                cols_num_hover = []
                for c in candidatos_hover:
                    if c in df_plot.columns and c not in cols_num_hover:
                        cols_num_hover.append(c)

                for c in cols_num_hover:
                    df_plot[c] = pd.to_numeric(df_plot[c].astype(str).str.replace(',', '.'), errors='coerce')

                def _resumir_textos(s):
                    vals = list(pd.unique(s.dropna().astype(str)))
                    return ', '.join(vals[:3]) + (' …' if len(vals) > 3 else '')

                agg = {c: 'mean' for c in cols_num_hover}
                agg['Quantidade de Amostras'] = 'first'
                if col_cultura_mapa is not None:
                    agg[col_cultura_mapa] = _resumir_textos
                if col_mun_mapa is not None:
                    agg[col_mun_mapa] = _resumir_textos

                df_mapa_visual = df_plot.groupby([lat_col, lon_col], as_index=False).agg(agg)
                df_mapa_visual = df_mapa_visual.rename(columns={c: f"{c} (média)" for c in cols_num_hover})

                hover = {'Quantidade de Amostras': True}
                if col_mun_mapa is not None and col_mun_mapa in df_mapa_visual.columns:
                    hover[col_mun_mapa] = True
                if col_cultura_mapa is not None and col_cultura_mapa in df_mapa_visual.columns:
                    hover[col_cultura_mapa] = True
                for c in cols_num_hover:
                    hover[f"{c} (média)"] = ':.2f'

                kw_mapa = dict(
                    lat=lat_col, lon=lon_col, hover_data=hover,
                    hover_name=col_mun_mapa if (col_mun_mapa and col_mun_mapa in df_mapa_visual.columns) else None,
                    size='Quantidade de Amostras', size_max=25, zoom=3.5,
                    center={"lat": -15.7801, "lon": -47.9292}
                )
                if hasattr(px, 'scatter_map'):
                    fig_map = px.scatter_map(df_mapa_visual, map_style="open-street-map", **kw_mapa)
                else:
                    fig_map = px.scatter_mapbox(df_mapa_visual, mapbox_style="open-street-map", **kw_mapa)

                fig_map.update_traces(marker=dict(color='#2e7d32', opacity=0.7))
                fig_map.update_layout(margin={"r": 0, "t": 0, "l": 0, "b": 0}, height=550)

                st.plotly_chart(fig_map, **KW_PLOT)
            else:
                st.warning("Aviso: Nenhuma amostra encontrada para os filtros selecionados.")
        else:
            st.error("❌ Não foram encontradas colunas de 'LATITUDE' e 'LONGITUDE'. Execute a aba 'Adicionar Novas Informações' primeiro.")

# Tela de Estatística Descritiva: Permite dividir a planilha em pequenos blocos ("classes")
# baseados em uma variável central (geralmente Argila), gerando tabelas e histogramas com os Níveis Críticos.
elif pagina_selecionada == 'Cálculo de NCs':
    st.title('📊 Cálculo Dinâmico de Níveis Críticos (NCs)')
    st.write('Defina a variável geradora de classes, selecione os indicadores desejados e compare os Níveis Críticos no histograma.')

    df_para_nc = None
    if 'df_limpo' in st.session_state:
        st.info("Utilizando a planilha processada nas etapas anteriores.")
        df_para_nc = st.session_state['df_limpo'].copy()
    else:
        arquivo_nc = st.file_uploader('Ou faça o upload de uma planilha já ajustada (.xlsx)', type=['xlsx'])
        if arquivo_nc is not None:
            df_temp = pd.read_excel(arquivo_nc)
            df_temp.columns = df_temp.columns.astype(str).str.strip().str.lower()
            df_para_nc = df_temp

    if df_para_nc is not None:
        df_para_nc, avisos_tex_nc = aplicar_trava_textura_0_100(df_para_nc)
        for av in avisos_tex_nc:
            st.warning(f"⚠️ {av}")

        colunas_disponiveis = df_para_nc.columns.tolist()

        st.subheader("1. Configurações Estatísticas e de Classes")
        col_a1, col_a2, col_a3, col_a4 = st.columns(4)

        with col_a1:
            idx_var_classe = colunas_disponiveis.index('argila') if 'argila' in colunas_disponiveis else 0
            col_geradora_classes = st.selectbox("Variável de Estratificação (x):", colunas_disponiveis, index=idx_var_classe)
        with col_a2:
            n_min_input = st.number_input("Amostras Mínimas (n_min):", min_value=1, max_value=1000, value=80, step=1)
        with col_a3:
            default_h = 5.0
            if col_geradora_classes:
                var_lower = col_geradora_classes.lower()
                if 'pma' in var_lower:
                    default_h = 200.0
                elif 'altitude' in var_lower:
                    default_h = 100.0
                elif 'tma' in var_lower:
                    default_h = 2.0
            h_input = st.number_input("Largura Base da Classe (h):", min_value=0.1, value=default_h, step=1.0)
        with col_a4:
            perc_escolhido = st.number_input("Percentil para o NC (ex: 80):", min_value=1, max_value=99, value=80, step=1)
            perc_decimal = perc_escolhido / 100.0

        st.subheader("2. Mapeamento de Indicadores")
        indicadores_escolhidos = renderizar_seletor_indicadores_generico(colunas_disponiveis, "aba_nc")

        st.subheader("3. Filtro de Culturas")
        col_cultura, culturas_selecionadas = renderizar_filtro_culturas_sincronizado(df_para_nc, "aba_nc")

        exibir_painel_visual_sincronizacao(indicadores_escolhidos, culturas_selecionadas)

        df_trabalho = (
            df_para_nc[df_para_nc[col_cultura].astype(str).isin(culturas_selecionadas)].copy()
            if (col_cultura and len(culturas_selecionadas) > 0) else df_para_nc.copy()
        )

        st.subheader("4. Execução do Cálculo Adaptativo")
        if st.button(f'Calcular Níveis Críticos (NC{perc_escolhido})', type="primary"):
            if not indicadores_escolhidos:
                st.error("⚠️ Selecione pelo menos um indicador no Passo 2.")
                st.stop()

            with st.spinner('Calculando NCs...'):
                df_trabalho[col_geradora_classes] = pd.to_numeric(
                    df_trabalho[col_geradora_classes].astype(str).str.replace(',', '.'), errors='coerce'
                )
                df_trabalho = df_trabalho.dropna(subset=[col_geradora_classes])

                if eh_variavel_textura(col_geradora_classes):
                    df_trabalho = df_trabalho[df_trabalho[col_geradora_classes].between(0.0, 100.0)].copy()

                if df_trabalho.empty:
                    st.error('Nenhuma amostra com valor numérico válido na variável de estratificação.')
                    st.stop()

                v_min = df_trabalho[col_geradora_classes].min()
                v_max = df_trabalho[col_geradora_classes].max()
                a_j = np.floor(v_min / h_input) * h_input

                classes_geradas = []
                limite_inferior = a_j

                while limite_inferior <= v_max:
                    k = 1
                    limite_superior = limite_inferior + (k * h_input)
                    while True:
                        if limite_superior >= v_max:
                            n_amostras = ((df_trabalho[col_geradora_classes] >= limite_inferior) & (df_trabalho[col_geradora_classes] <= limite_superior)).sum()
                        else:
                            n_amostras = ((df_trabalho[col_geradora_classes] >= limite_inferior) & (df_trabalho[col_geradora_classes] < limite_superior)).sum()

                        if n_amostras >= n_min_input or limite_superior >= v_max:
                            break
                        k += 1
                        limite_superior = limite_inferior + (k * h_input)

                    classes_geradas.append({'lim_inf': limite_inferior, 'lim_sup': limite_superior, 'n': n_amostras})
                    limite_inferior = limite_superior
                    if limite_superior >= v_max:
                        break

                if len(classes_geradas) > 1 and classes_geradas[-1]['n'] < n_min_input:
                    classe_residual = classes_geradas.pop()
                    classes_geradas[-1]['lim_sup'] = classe_residual['lim_sup']
                    classes_geradas[-1]['n'] += classe_residual['n']

                def mapear_para_classe(val, lista_classes):
                    for idx, c in enumerate(lista_classes):
                        is_last = (idx == len(lista_classes) - 1)
                        if c['lim_inf'] <= val < c['lim_sup'] or (is_last and val <= c['lim_sup']):
                            return rotulo_classe(c['lim_inf'], c['lim_sup'])
                    return np.nan

                df_trabalho['classe_final'] = df_trabalho[col_geradora_classes].apply(
                    lambda x: mapear_para_classe(x, classes_geradas)
                )

                resultados_nc = []
                for classe, grupo in df_trabalho.groupby('classe_final', observed=False):
                    if len(grupo) == 0:
                        continue
                    linha = {'Classe_Variavel': classe, 'N_Amostras': len(grupo)}

                    for sel_ind in indicadores_escolhidos:
                        vals = pd.to_numeric(grupo[sel_ind].astype(str).str.replace(',', '.'), errors='coerce').dropna()
                        if eh_variavel_textura(sel_ind):
                            vals = vals[vals.between(0.0, 100.0)]
                        linha[f'N_Valido_{sel_ind}'] = len(vals)
                        linha[f'NC{perc_escolhido}_{sel_ind}_Empirico'] = round(vals.quantile(perc_decimal), 3) if len(vals) > 0 else np.nan
                        nc_log = calcular_nc_lognormal(vals, perc_decimal)
                        linha[f'NC{perc_escolhido}_{sel_ind}_Lognormal'] = round(nc_log, 3) if pd.notna(nc_log) else np.nan

                    resultados_nc.append(linha)

                if not resultados_nc:
                    st.error('Não foi possível formar classes com os dados informados.')
                    st.stop()

                df_nc_final = pd.DataFrame(resultados_nc)
                ordem_classes = {rotulo_classe(c['lim_inf'], c['lim_sup']): c['lim_inf'] for c in classes_geradas}
                df_nc_final['sort_key'] = df_nc_final['Classe_Variavel'].map(ordem_classes)
                df_nc_final = df_nc_final.sort_values('sort_key').drop(columns=['sort_key'])

                st.session_state['df_nc_final'] = df_nc_final
                st.session_state['var_grafico'] = col_geradora_classes
                st.session_state['perc_nc_salvo'] = perc_escolhido
                st.success('Cálculo das classes adaptativas finalizado com sucesso!')

        if 'df_nc_final' in st.session_state:
            df_resultado = st.session_state['df_nc_final']
            st.dataframe(df_resultado, **KW_DF)

            st.download_button(
                '📥 Baixar Tabela de Níveis Críticos (.xlsx)',
                data=gerar_excel_bytes(df_resultado),
                file_name='NIVEIS_CRITICOS_NC.xlsx',
                mime=MIME_XLSX
            )

            st.divider()
            st.subheader("5. Visualização Comparativa dos Níveis Críticos")
            var_grafico = st.session_state.get('var_grafico', 'Variável')
            st.write(
                f"Compare os Níveis Críticos (Empírico vs. Lognormal) gerados de acordo com as classes de **{var_grafico.upper()}**."
            )

            prefixos_nc = sorted({col[:-9] for col in df_resultado.columns if col.endswith("_Empirico")})

            if len(prefixos_nc) > 0:
                prefixo_selecionado = st.selectbox(
                    "Selecione o Indicador para Comparação (Eixo Y):",
                    prefixos_nc
                )
                col_empirico = f"{prefixo_selecionado}_Empirico"
                col_lognormal = f"{prefixo_selecionado}_Lognormal"

                fig_bar = go.Figure()
                if col_empirico in df_resultado.columns:
                    fig_bar.add_trace(
                        go.Bar(
                            x=df_resultado['Classe_Variavel'],
                            y=df_resultado[col_empirico],
                            name='Empírico',
                            marker_color='#2e7d32',
                            text=df_resultado[col_empirico],
                            texttemplate='%{text:.2f}',
                            textposition='outside'
                        )
                    )
                if col_lognormal in df_resultado.columns:
                    fig_bar.add_trace(
                        go.Bar(
                            x=df_resultado['Classe_Variavel'],
                            y=df_resultado[col_lognormal],
                            name='Lognormal',
                            marker_color='#1f77b4',
                            text=df_resultado[col_lognormal],
                            texttemplate='%{text:.2f}',
                            textposition='outside'
                        )
                    )

                fig_bar.update_layout(
                    barmode='group',
                    bargap=0.0,
                    bargroupgap=0.0,
                    title=f"Comparação de {prefixo_selecionado} por Classe de {var_grafico.capitalize()}",
                    xaxis_title=f"Classe de {var_grafico.capitalize()}",
                    yaxis_title="Valor do Nível Crítico",
                    xaxis=dict(type='category'),
                    margin=dict(l=20, r=20, t=50, b=20),
                    height=500
                )
                st.plotly_chart(fig_bar, **KW_PLOT)
            else:
                st.info("Nenhum indicador foi mapeado para gerar gráficos.")

# Tela de Engenharia de Fórmulas: Uma área onde o usuário (via interface) digita a
# expressão algébrica que define o NC para cada indicador sem precisar mexer no código python diretamente.
elif pagina_selecionada == 'Estruturação das Equações de NC':
    st.title('📐 Estruturação Manual das Equações de NC')
    st.write('Os indicadores e culturas estão integrados com a aba de Cálculo de NCs. Estruture e valide as equações para envio à Sigmoide.')

    if 'df_limpo' not in st.session_state:
        st.warning("⚠️ Carregue uma planilha nas abas anteriores antes de estruturar as equações.")
        st.stop()

    df_base, _ = aplicar_trava_textura_0_100(st.session_state['df_limpo'])
    colunas_disp = df_base.columns.tolist()

    st.subheader("1. Mapeamento de Indicadores e Filtro de Culturas")
    indicadores_eq = renderizar_seletor_indicadores_generico(colunas_disp, "aba_eq")
    _, culturas_eq = renderizar_filtro_culturas_sincronizado(df_base, "aba_eq")

    exibir_painel_visual_sincronizacao(indicadores_eq, culturas_eq)

    st.subheader("2. Seleção das Variáveis Ambientais (Preditoras)")
    vars_salvas_est = st.session_state.get('vars_preditoras', [c for c in ['argila', 'altitude'] if c in colunas_disp])
    variaveis = st.multiselect(
        "Escolha as variáveis preditoras utilizadas nas equações (ex: argila, silte, areia, altitude, tma, pma):",
        colunas_disp,
        default=[v for v in vars_salvas_est if v in colunas_disp]
    )

    if variaveis and indicadores_eq:
        st.subheader("3. Guia Rápido de Funções e Operadores Matemáticos")
        with st.expander("📖 Ver funções matemáticas suportadas (Log, Exponencial, Raiz, Potência)", expanded=False):
            col_g1, col_g2 = st.columns(2)
            with col_g1:
                st.markdown("""
                **Operadores Básicos:**
                * Soma e Subtração: `+` e `-`
                * Multiplicação e Divisão: `*` e `/`
                * Potência (Ex: $x^2$): `argila ** 2`
                * Casas Decimais (usar ponto): `3.3065`
                * Constantes Matemáticas: `pi` ($\pi$) e `e` ($e$)
                """)
            with col_g2:
                st.markdown("""
                **Funções Matemáticas Avançadas:**
                * Logaritmo Natural ($\ln$): `log(argila)` ou `ln(argila)`
                * Logaritmo Base 10 ($\log_{10}$): `log10(argila)`
                * Exponencial ($e^x$): `exp(0.05 * tma)`
                * Raiz Quadrada ($\sqrt{x}$): `sqrt(altitude)`
                * Módulo / Trigonometria: `abs(x)`, `sin(x)`, `cos(x)`, `tan(x)`
                """)
            st.caption(f"💡 **Variáveis liberadas para uso nas fórmulas:** `{', '.join(variaveis)}`")

        st.subheader("4. Escrita e Validação das Equações por Indicador")
        equacoes_atuais = st.session_state.get('equacoes_construidas', {})
        novas_equacoes_input = {}

        for ind in indicadores_eq:
            valor_salvo = equacoes_atuais.get(ind, "")
            eq_txt = st.text_area(
                f"Equação de NC para **{ind}**:",
                value=valor_salvo,
                placeholder=f"Ex: 234.54 + 3.30 * {variaveis[0]} - 0.02 * ({variaveis[0]}**2)",
                height=70,
                key=f"input_eq_{ind}"
            )
            novas_equacoes_input[ind] = eq_txt
            if eq_txt.strip():
                ok_ind, msg_ind = validar_formula(eq_txt, variaveis)
                if ok_ind:
                    st.caption(f"✅ Sintaxe válida para `{ind}`.")
                else:
                    st.error(f"❌ {ind}: {msg_ind}")

        st.divider()

        if st.button("Enviar Equações para o Cálculo da Sigmoide", type="primary"):
            erros_envio = []
            equacoes_limpas = {}
            for ind, eq_texto in novas_equacoes_input.items():
                if eq_texto.strip():
                    val_ok, val_msg = validar_formula(eq_texto, variaveis)
                    if not val_ok:
                        erros_envio.append(f"{ind}: {val_msg}")
                    else:
                        equacoes_limpas[ind] = eq_texto.strip()

            if erros_envio:
                st.error("⚠️ Corrija os erros abaixo antes de enviar as equações:")
                for err in erros_envio:
                    st.write(f"- {err}")
            elif not equacoes_limpas:
                st.warning("⚠️ Preencha pelo menos uma equação válida antes de enviar.")
            else:
                st.session_state['equacoes_construidas'] = equacoes_limpas
                st.session_state['vars_preditoras'] = variaveis
                st.success("✅ Equações enviadas com sucesso! Avance para a aba 'Cálculo da Sigmoide'.")
    else:
        st.info("💡 Selecione pelo menos um Indicador no Passo 1 e uma Variável Ambiental no Passo 2.")

# Tela de Execução e Qualidade Final (Sigmoide): Aqui o sistema consolida todas as escolhas feitas,
# exibe simuladores individuais (como a variável reage à Sigmoide) e processa a planilha inteira 
# gerando notas (índices de qualidade) entre 0 e 1.
elif pagina_selecionada == 'Cálculo da Sigmoide':
    st.title('📈 Processamento e Simulador da Sigmoide')
    st.write('Visualize as equações consolidadas (bloqueadas contra edição), filtre as culturas desejadas e execute o cálculo em lote.')

    df_sigmoide = None
    if 'df_limpo' in st.session_state:
        df_sigmoide = st.session_state['df_limpo'].copy()
    else:
        arquivo_sig = st.file_uploader('Faça o upload manual da planilha (.xlsx)', type=['xlsx'], key='uploader_sig_inicial')
        if arquivo_sig is not None:
            df_temp = pd.read_excel(arquivo_sig)
            df_temp.columns = df_temp.columns.astype(str).str.strip().str.lower()
            df_sigmoide = df_temp

    equacoes_oficiais = st.session_state.get('equacoes_construidas', {})
    variaveis_selecionadas = st.session_state.get('vars_preditoras', [])

    if not equacoes_oficiais or not variaveis_selecionadas:
        st.warning("⚠️ Nenhuma equação foi enviada ainda. Estruture as equações na aba **'Estruturação das Equações de NC'** e clique no botão de envio.")
        st.stop()

    st.subheader("1. Filtro de Culturas e Painel de Sincronização")
    col_cult_sig, culturas_ativas_sig = (None, st.session_state.get('culturas_ativas', []))
    if df_sigmoide is not None:
        df_sigmoide, avisos_tex_sig = aplicar_trava_textura_0_100(df_sigmoide)
        for av in avisos_tex_sig:
            st.warning(f"⚠️ {av}")
        col_cult_sig, culturas_ativas_sig = renderizar_filtro_culturas_sincronizado(df_sigmoide, "aba_sig")

    exibir_painel_visual_sincronizacao(list(equacoes_oficiais.keys()), culturas_ativas_sig)

    st.subheader("2. Equações de Níveis Críticos Consolidadas (Somente Leitura)")
    st.caption("🔒 A edição das equações está bloqueada nesta aba. Para alterar, utilize a aba 'Estruturação das Equações de NC'.")
    for ind, eq_str in equacoes_oficiais.items():
        st.markdown(f"**Indicador `{ind}`:**")
        st.code(eq_str, language="python")

    st.divider()

    st.subheader("🧪 Simuladores Interativos")
    st.markdown("#### Parâmetros Ambientais Globais")
    sim_values = {}
    cols_amb = st.columns(len(variaveis_selecionadas))
    for i, var in enumerate(variaveis_selecionadas):
        with cols_amb[i]:
            if eh_variavel_textura(var):
                sim_values[var] = st.number_input(
                    f"{var} (0 a 100%)", min_value=0.0, max_value=100.0, value=30.0, step=1.0, key=f"sim_var_{var}"
                )
            else:
                val_inicial = 500.0 if 'altitude' in var.lower() else 20.0
                sim_values[var] = st.number_input(f"{var} Global", value=val_inicial, step=1.0, key=f"sim_var_{var}")

    st.markdown("#### Valores Analíticos Individuais e Curvas da Sigmoide")
    indicadores_com_eq = list(equacoes_oficiais.keys())
    cores_ciclo = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b', '#e377c2']

    def gerar_grafico_sigmoide(formula, valor_amostra, nome_ind, cor_linha):
        try:
            df_sim = pd.DataFrame([sim_values])
            nc_sim = float(avaliar_formula(df_sim, formula).iloc[0])
            b_sim = resolver_b_linha(nc_sim)

            if pd.isna(b_sim) or b_sim <= 0:
                return None, f"**{nome_ind}:** Erro no cálculo de B (NC={nc_sim:.1f}). Verifique o domínio matemático."

            u_sim = 2 * b_sim
            s_sim = 1.25 / b_sim
            nota_p = aplicar_sigmoide(valor_amostra, b_sim, s_sim)

            limite_x = min(u_sim * 1.2, 100.0) if eh_variavel_textura(nome_ind) else u_sim * 1.2
            x_curve = np.linspace(0.1, max(limite_x, 1.0), 500)
            y_curve = 1.0 / (1.0 + ((b_sim / x_curve) ** (2 * s_sim * (b_sim + x_curve))))

            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=x_curve, y=y_curve, mode='lines', name='Qualidade', line=dict(color=cor_linha, width=3),
                hovertemplate='Valor: %{x:.1f}<br>Nota: %{y:.3f}<extra></extra>'
            ))
            fig.add_trace(go.Scatter(
                x=[valor_amostra], y=[nota_p], mode='markers', name='Amostra',
                marker=dict(color='red', size=12, line=dict(color='black', width=1)),
                hovertemplate='<b>Amostra</b><br>Valor: %{x}<br>Nota: %{y:.3f}<extra></extra>'
            ))
            fig.add_vline(x=nc_sim, line_dash="dash", line_color="green", opacity=0.7)
            fig.add_annotation(
                x=nc_sim, y=0.1, text=f"NC ({nc_sim:.1f})", showarrow=False,
                textangle=-90, xshift=-15, font=dict(color="green")
            )

            fig.update_layout(
                title=f"Curva: {nome_ind}", xaxis_title="Valor Analítico", yaxis_title="Nota (0 a 1)",
                yaxis=dict(range=[-0.05, 1.05]), hovermode="x unified",
                margin=dict(l=20, r=20, t=40, b=20), height=350, showlegend=False
            )
            return fig, f"**{nome_ind}** | NC: {nc_sim:.1f} | Nota: **{nota_p:.3f}**"
        except Exception as e:
            return None, f"**{nome_ind}:** Erro na execução da fórmula. Detalhe: {e}"

    for inicio in range(0, len(indicadores_com_eq), 3):
        fatia_ind = indicadores_com_eq[inicio:inicio + 3]
        cols_sim = st.columns(len(fatia_ind))
        for j, ind in enumerate(fatia_ind):
            cor_atual = cores_ciclo[(inicio + j) % len(cores_ciclo)]
            with cols_sim[j]:
                max_val_ind = 100.0 if eh_variavel_textura(ind) else 10000.0
                val_padrao_ind = 30.0 if eh_variavel_textura(ind) else 100.0
                val_amostra_ind = st.number_input(
                    f"Valor Amostra ({ind})",
                    min_value=0.0,
                    max_value=max_val_ind,
                    value=min(val_padrao_ind, max_val_ind),
                    step=5.0,
                    key=f"val_amostra_{ind}"
                )
                fig_ind, msg_ind = gerar_grafico_sigmoide(equacoes_oficiais[ind], val_amostra_ind, ind, cor_atual)
                if fig_ind:
                    st.plotly_chart(fig_ind, **KW_PLOT)
                st.info(msg_ind)

    st.divider()

    st.subheader("📚 Processamento em Lote (Enriquecimento da Planilha)")
    if df_sigmoide is not None:
        if st.button('Processar Todas as Linhas da Planilha', type="primary"):
            with st.spinner('Calculando parâmetros e pontuações em lote...'):
                df_final = df_sigmoide.copy()

                if col_cult_sig and culturas_ativas_sig:
                    df_final = df_final[df_final[col_cult_sig].astype(str).isin(culturas_ativas_sig)].copy()

                for var in variaveis_selecionadas:
                    if var in df_final.columns:
                        df_final[var] = pd.to_numeric(df_final[var].astype(str).str.replace(',', '.'), errors='coerce')
                        if eh_variavel_textura(var):
                            df_final.loc[~df_final[var].between(0.0, 100.0), var] = np.nan

                colunas_resultado = [v for v in variaveis_selecionadas if v in df_final.columns]
                n_nan_dict = {}

                for ind, f in equacoes_oficiais.items():
                    if ind not in df_final.columns:
                        continue
                    df_final[ind] = pd.to_numeric(df_final[ind].astype(str).str.replace(',', '.'), errors='coerce')
                    if eh_variavel_textura(ind):
                        df_final.loc[~df_final[ind].between(0.0, 100.0), ind] = np.nan

                    df_final[f'NC_{ind}'] = avaliar_formula(df_final, f)
                    b_por_nc = {nc: resolver_b_linha(nc) for nc in df_final[f'NC_{ind}'].dropna().unique()}
                    df_final[f'B_{ind}'] = df_final[f'NC_{ind}'].map(b_por_nc)
                    df_final[f'S_{ind}'] = 1.25 / df_final[f'B_{ind}']
                    df_final[f'Nota_{ind}'] = [
                        aplicar_sigmoide(x, B, S)
                        for x, B, S in zip(df_final[ind], df_final[f'B_{ind}'], df_final[f'S_{ind}'])
                    ]
                    n_nan_dict[ind] = int(df_final[f'Nota_{ind}'].isna().sum())
                    for c in (ind, f'NC_{ind}', f'Nota_{ind}'):
                        if c not in colunas_resultado:
                            colunas_resultado.append(c)

                st.session_state['sig_resultado'] = {
                    'preview': df_final[colunas_resultado].head(15),
                    'excel': gerar_excel_bytes(df_final),
                    'n_nan': n_nan_dict,
                }

        res_sig = st.session_state.get('sig_resultado')
        if res_sig is not None:
            st.success('Planilha processada e pontuada com sucesso para todos os indicadores configurados!')
            for ind, n_nan in res_sig['n_nan'].items():
                if n_nan:
                    st.warning(f"Nota_{ind}: {n_nan} linha(s) ficaram sem nota (valor ausente, fora de 0-100% ou NC inválido).")
            st.dataframe(res_sig['preview'], **KW_DF)
            st.download_button(
                '📥 Baixar Planilha Pontuada (.xlsx)',
                data=res_sig['excel'],
                file_name='PLANILHA_PONTUADA_SIGMOIDE.xlsx',
                mime=MIME_XLSX
            )
