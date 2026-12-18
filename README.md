# Etanol no Brasil · visão por empresa

App em [Streamlit](https://streamlit.io) que analisa a **capacidade autorizada de produção de etanol** no nível da empresa e da usina, a partir das planilhas mensais de capacidade por usina (jan/2018 a nov/2026).

## O que o app mostra

- **Indicadores**: número de empresas e usinas, capacidade total, fatia das 10 maiores e usinas em recuperação judicial, com variação sobre um mês de comparação.
- **Visão geral**: as maiores empresas, quem mais ganhou e perdeu capacidade, e a concentração do setor ao longo do tempo (top 5, top 10 e índice HHI).
- **Ranking de empresas**: tabela com busca por nome ou CNPJ e download em CSV.
- **Empresa**: evolução mensal da capacidade e do número de usinas de uma empresa, com a lista das usinas dela.
- **Usinas**: todas as usinas, com a situação de cada uma (ativa, nova ou saiu).
- **Entradas e saídas**: usinas que entraram ou saíram do cadastro entre os dois meses, e o saldo por estado.

Na barra lateral dá para escolher o mês de referência, o mês de comparação, a região, o estado e se o ranking usa a capacidade de hidratado ou de anidro.

## Definições

- **Empresa** é a raiz do CNPJ (8 primeiros dígitos), ou seja, a pessoa jurídica. Grupos econômicos formados por várias empresas (ex.: Raízen, Atvos) aparecem separados.
- **Capacidades** estão em m³ por dia. Hidratado e anidro não se somam: a mesma usina costuma poder produzir um ou outro.
- **Recuperação judicial** é identificada pelo texto da razão social.
- Uma troca de CNPJ (venda, reorganização) aparece como uma usina que saiu e outra que entrou.
- O cadastro ainda estava sendo preenchido ao longo de 2018, por isso os primeiros meses têm menos usinas.

## Rodar localmente

```bash
python -m venv .venv
source .venv/bin/activate        # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Publicar no Streamlit Community Cloud

1. Suba este repositório para o GitHub.
2. Acesse [share.streamlit.io](https://share.streamlit.io), clique em **Create app** e escolha o repositório.
3. Em *Main file path*, informe `app.py` e clique em **Deploy**.

## Atualizar os dados

Coloque novos arquivos com o nome `Etanol_Capacidade_*.csv` na pasta `data/`, com as mesmas colunas:

`Mês/Ano, Razão Social, CNPJ, Região, Estado, Município, Capacidade Produção Etanol Anidro (m³/d), Capacidade Produção Etanol Hidratado (m³/d)`

O app lê todos os arquivos da pasta e junta os meses automaticamente.

## Estrutura

```
.
├── app.py                 # o app
├── requirements.txt
├── .streamlit/config.toml
└── data/
    ├── Etanol_Capacidade_2018-2020.csv
    └── Etanol_Capacidade_2021-2026.csv
```
