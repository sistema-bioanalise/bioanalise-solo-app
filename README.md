# 🌱 Sistema de Bioanálise de Solo

Aplicação web interativa desenvolvida em Python e Streamlit para higienização de dados edáficos, enriquecimento geográfico/climático, análise espacial, cálculo adaptativo de Níveis Críticos (NCs) e avaliação da qualidade do solo por meio de funções sigmoides.

---

## 📋 Sumário

- [Visão Geral e Fluxo de Dados](#-visão-geral-e-fluxo-de-dados)
- [Funcionalidades do Sistema](#-funcionalidades-do-sistema)
- [Estrutura do Repositório](#-estrutura-do-repositório)
- [Padrão das Planilhas de Entrada](#-padrão-das-planilhas-de-entrada)
- [Execução Local](#-execução-local)
- [Deploy e Configuração de Secrets](#-deploy-e-configuração-de-secrets)

---

## 🔄 Visão Geral e Fluxo de Dados

O sistema opera em um fluxo sequencial integrado via memória de sessão (`st.session_state`), permitindo que a planilha tratada em uma etapa avance automaticamente para as seguintes — embora cada módulo também aceite o upload direto de arquivos `.xlsx` independentes.

```mermaid
flowchart LR
    A[1. Ajuste de Planilhas] --> B[2. Cruzamento IBGE / Clima]
    B --> C[3. Mapa de Amostras]
    B --> D[4. Cálculo de NCs]
    D --> E[5. Equações de NC]
    E --> F[6. Cálculo da Sigmoide]
