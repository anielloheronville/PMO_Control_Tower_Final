import dash
from dash import html, dcc, callback, Input, Output, dash_table
import plotly.express as px
import pandas as pd
import sqlite3
from datetime import date
import os
import dash_bootstrap_components as dbc
from dash_iconify import DashIconify

# Registra a página como a principal (homepage) da aplicação
dash.register_page(__name__, path='/', name="Painel de Controle (KPIs)")

# --- CONFIGURAÇÕES GLOBAIS DA PÁGINA ---
# Define o caminho absoluto para o banco de dados, garantindo que ele seja encontrado
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(os.path.dirname(SCRIPT_DIR), 'projeto_unico.db')

# Data de referência estática para a análise do painel. Em um sistema real, poderia ser date.today()
REPORT_DATE = date(2025, 9, 17) 

# --- LAYOUT "ESQUELETO" DA PÁGINA ---
# A função layout define a estrutura visual vazia, garantindo um carregamento instantâneo.
def layout():
    return dbc.Container([
        # Componente que dispara o callback para carregar o conteúdo da página
        dcc.Location(id='url-geral', refresh=False),
        
        # Título e descrição da página (o título será preenchido pelo callback)
        html.H2(id='main-title'),
        html.P(f"Data de Referência da Análise: {REPORT_DATE.strftime('%d de %B de %Y')}"),
        html.Hr(),
        
        # Spinner de carregamento que envolve toda a área de resultados dinâmicos
        dcc.Loading(type="circle", children=html.Div(id='conteudo-visao-geral'))
    ], fluid=True)


# --- CALLBACK ÚNICO PARA PREENCHER TODO O PAINEL ---
# Este callback é acionado uma vez quando a página é carregada.
# Ele executa todas as operações de dados e retorna o conteúdo completo para o layout.
@callback(
    Output('conteudo-visao-geral', 'children'),
    Output('main-title', 'children'),
    Input('url-geral', 'pathname')
)
def update_main_dashboard(pathname):
    
    # 1. Carregar Dados do Banco
    conn = sqlite3.connect(DB_FILE)
    
    # Query de alto nível para buscar nome do projeto e diretor
    query_geral = "SELECT p.nome_projeto, g.nome_gerente FROM portfolio p JOIN gerentes g ON p.fk_gerente_id = g.id WHERE p.id = 1"
    df_geral = pd.read_sql_query(query_geral, conn).iloc[0]
    project_name = df_geral['nome_projeto']
    manager_name = df_geral['nome_gerente']
    
    # Query da equipe de gestão completa
    df_managers = pd.read_sql_query("SELECT id, nome_gerente, area FROM gerentes ORDER BY id", conn)
    
    # Query principal que une o plano (tarefas) com o progresso (status_tarefas)
    query_tasks = "SELECT t.*, s.status, s.percentual_concluido, s.custo_realizado FROM tarefas t LEFT JOIN status_tarefas s ON t.id = s.fk_tarefa_id"
    df_tasks = pd.read_sql_query(query_tasks, conn)
    conn.close()
    
    df_tasks['status'].fillna('Planejada', inplace=True)

    # 2. Calcular Performance por Gerente
    # Calcula o Valor Agregado (EV) para cada tarefa
    df_tasks['valor_agregado'] = (df_tasks['percentual_concluido'].fillna(0) / 100) * df_tasks['custo_provavel']
    
    # Agrupa as métricas financeiras por gerente
    performance_gerente = df_tasks.groupby('fk_gerente_responsavel_id').agg(
        Custo_Planejado=('custo_provavel', 'sum'),
        Custo_Realizado=('custo_realizado', 'sum'),
        Valor_Agregado=('valor_agregado', 'sum')
    ).reset_index()
    
    # Calcula o % de conclusão para cada gerente, tratando divisão por zero
    performance_gerente['Progresso_%'] = (performance_gerente['Valor_Agregado'] / performance_gerente['Custo_Planejado'].replace(0, 1)) * 100
    
    # Junta os dados de performance com a lista de gerentes
    df_managers_perf = pd.merge(df_managers, performance_gerente, left_on='id', right_on='fk_gerente_responsavel_id', how='left').fillna(0)

    # 3. Calcular KPI Geral do Projeto
    overall_progress = (df_tasks['valor_agregado'].sum() / df_tasks['custo_provavel'].sum()) * 100
    
    # 4. Criar Gráficos e Tabelas
    
    # Gráfico de Status (Donut)
    status_counts = df_tasks['status'].value_counts()
    fig_donut = px.pie(status_counts, names=status_counts.index, values=status_counts.values, 
                       title="Status Geral das Tarefas", hole=0.5, template="plotly_dark")
    fig_donut.update_traces(textinfo='percent+label', textposition='outside')
    fig_donut.update_layout(showlegend=False, paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', margin=dict(t=40, b=20, l=20, r=20))
    
    # Tabela da Equipe de Gestão com Performance
    management_table = dash_table.DataTable(
        data=df_managers_perf.to_dict('records'),
        columns=[
            {'name': 'Nome', 'id': 'nome_gerente'},
            {'name': 'Área / Função', 'id': 'area'},
            {'name': 'Progresso (EV%)', 'id': 'Progresso_%', 'type': 'numeric', 'format': {'specifier': '.1f'}},
            {'name': 'Custo Planejado (PV)', 'id': 'Custo_Planejado', 'type': 'numeric', 'format': dash_table.FormatTemplate.money(0)},
            {'name': 'Custo Real (AC)', 'id': 'Custo_Realizado', 'type': 'numeric', 'format': dash_table.FormatTemplate.money(0)}
        ],
        style_cell={'backgroundColor': '#3A3F44', 'color': 'white', 'textAlign': 'left', 'border': '1px solid #475569'},
        style_header={'fontWeight': 'bold', 'backgroundColor': '#272B30'},
        style_data_conditional=[{'if': {'column_id': 'Progresso_%'}, 'textAlign': 'center'}]
    )

    # 5. Monta o layout final com todos os componentes
    page_content = html.Div([
        dbc.Card(dbc.CardBody(dbc.Row([
            dbc.Col(create_kpi_card("Project Name", project_name, "folder-2-line"), className="kpi-card-wrapper"),
            dbc.Col(create_kpi_card("Manager Name", manager_name, "user-line"), className="kpi-card-wrapper"),
            dbc.Col(create_kpi_card("Report Date", REPORT_DATE.strftime('%d/%m/%Y'), "calendar-line"), className="kpi-card-wrapper"),
            dbc.Col(create_kpi_card("Project Status", "Em Execução", "play-circle-line"), className="kpi-card-wrapper"),
            dbc.Col(create_kpi_card("Completed", f"{overall_progress:.1f}%", "percent-line"), className="kpi-card-wrapper"),
        ])), class_name="mb-4"),
        
        dbc.Row([
            # --- SINTAXE CORRIGIDA NESTA SEÇÃO ---
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_donut), className="chart-card"), width=4),
            dbc.Col(dbc.Card([dbc.CardHeader("Placar de Performance da Equipe"), dbc.CardBody(management_table)], className="chart-card"), width=8),
        ], class_name="g-3 mb-4"),
    ])
    
    page_title = f"Painel de Controle - {project_name}"
    
    return page_content, page_title

# --- Funções Auxiliares para criar componentes de layout ---
def create_kpi_card(title, value, icon):
    """Cria um card de KPI estilizado."""
    return dbc.Card(dbc.CardBody([
        html.Div([
            DashIconify(icon=f"ri:{icon}", width=30, className="me-3", style={'color': '#4ade80'}),
            html.Div([
                html.H5(title, className="kpi-title"),
                html.H4(value, className="kpi-value"),
            ]),
        ], className="d-flex align-items-center")
    ]), className="kpi-card")