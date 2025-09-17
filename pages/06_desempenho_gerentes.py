import dash
from dash import html, dcc, callback, Input, Output, State, dash_table
import plotly.graph_objects as go
import pandas as pd
import sqlite3
import os
import dash_bootstrap_components as dbc
from datetime import date

# Registra a nova página na aplicação
dash.register_page(__name__, name="Desempenho por Gerente", path="/desempenho-gerentes")

# --- CONFIGURAÇÕES ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(os.path.dirname(SCRIPT_DIR), 'projeto_unico.db')

# --- LAYOUT DA PÁGINA ---
def layout():
    return dbc.Container([
        # TÍTULO COM MAIS DESTAQUE
        html.H2("Painel de Performance por Gerente", className="text-light mb-4"),
        html.P("Visão geral da performance da equipe de gestão e análise detalhada por responsável."),
        html.Hr(),
        
        # 1. Tabela Principal (Placar de Performance)
        dbc.Card([
            # CABEÇALHO DO CARD COM MAIS DESTAQUE
            dbc.CardHeader(html.H5("Placar de Performance Geral da Equipe", className="mb-0")),
            dbc.CardBody([
                # TEXTO INSTRUTIVO COM COR PADRÃO (NÃO MAIS "OPACA")
                html.P("Selecione um gerente na tabela abaixo para uma análise detalhada."),
                dash_table.DataTable(
                    id='manager-summary-table',
                    row_selectable='single',
                    style_cell={'backgroundColor': '#3A3F44', 'color': 'white', 'textAlign': 'left'},
                    style_header={'fontWeight': 'bold', 'backgroundColor': '#272B30', 'color': 'white'},
                    style_data_conditional=[
                        {'if': {'state': 'selected'}, 'backgroundColor': 'rgba(239, 68, 68, 0.3)', 'border': '1px solid #EF4444'}
                    ]
                )
            ])
        ]),
        
        # 2. Área de Detalhes (será preenchida pelo callback)
        dcc.Loading(type="circle", children=html.Div(id='manager-detail-view', className="mt-4"))

    ], fluid=True)


# --- CALLBACK 1: Para popular a tabela principal no carregamento da página ---
@callback(
    Output('manager-summary-table', 'columns'),
    Output('manager-summary-table', 'data'),
    Input('url', 'pathname') 
)
def update_summary_table(pathname):
    if pathname == '/desempenho-gerentes':
        conn = sqlite3.connect(DB_FILE)
        df_managers = pd.read_sql_query("SELECT id, nome_gerente, area FROM gerentes ORDER BY id", conn)
        query_tasks = "SELECT t.*, s.status, s.percentual_concluido, s.custo_realizado FROM tarefas t LEFT JOIN status_tarefas s ON t.id = s.fk_tarefa_id"
        df_tasks = pd.read_sql_query(query_tasks, conn)
        conn.close()

        df_tasks['valor_agregado'] = (df_tasks['percentual_concluido'].fillna(0) / 100) * df_tasks['custo_provavel']
        performance_gerente = df_tasks.groupby('fk_gerente_responsavel_id').agg(
            Custo_Planejado=('custo_provavel', 'sum'),
            Valor_Agregado=('valor_agregado', 'sum')
        ).reset_index()
        performance_gerente['Progresso_%'] = (performance_gerente['Valor_Agregado'] / performance_gerente['Custo_Planejado'].replace(0, 1)) * 100
        df_managers_perf = pd.merge(df_managers, performance_gerente, left_on='id', right_on='fk_gerente_responsavel_id', how='left').fillna(0)
        
        columns = [
            {'name': 'Gerente', 'id': 'nome_gerente'},
            {'name': 'Área / Função', 'id': 'area'},
            {'name': 'Progresso (EV%)', 'id': 'Progresso_%', 'type': 'numeric', 'format': {'specifier': '.1f'}},
            {'name': 'Orçamento (PV)', 'id': 'Custo_Planejado', 'type': 'numeric', 'format': dash_table.FormatTemplate.money(0)},
        ]
        data = df_managers_perf.to_dict('records')
        return columns, data
    return [], []


# --- CALLBACK 2: Para mostrar os detalhes do gerente selecionado (Drill-Down) ---
@callback(
    Output('manager-detail-view', 'children'),
    Input('manager-summary-table', 'derived_virtual_selected_rows'),
    State('manager-summary-table', 'data')
)
def update_detail_view(selected_rows, table_data):
    if not selected_rows:
        return None # Retorna None para manter a área de detalhes vazia até a seleção

    selected_manager_data = table_data[selected_rows[0]]
    manager_id = selected_manager_data['id']
    manager_name = selected_manager_data['nome_gerente']

    conn = sqlite3.connect(DB_FILE)
    query_tasks = f"SELECT t.*, s.status, s.percentual_concluido, s.custo_realizado FROM tarefas t LEFT JOIN status_tarefas s ON t.id = s.fk_tarefa_id WHERE t.fk_gerente_responsavel_id = {manager_id}"
    df_manager_tasks = pd.read_sql_query(query_tasks, conn)
    df_fluxo = pd.read_sql_query("SELECT * FROM fluxo_caixa_planejado", conn)
    conn.close()

    evm_data = calculate_evm_for_manager(df_manager_tasks, df_fluxo)
    
    fig_cpi = create_indicator(evm_data['CPI'], "Índice de Custo (CPI)", 0.95, 1.05)
    fig_spi = create_indicator(evm_data['SPI'], "Índice de Prazo (SPI)", 0.95, 1.05)
    
    tasks_table = dash_table.DataTable(
        data=df_manager_tasks.to_dict('records'),
        columns=[
            {'name': 'ID', 'id': 'id'}, {'name': 'Tarefa', 'id': 'tarefa'},
            {'name': 'Status', 'id': 'status'}, {'name': '% Concluído', 'id': 'percentual_concluido'},
            {'name': 'Custo Previsto', 'id': 'custo_provavel', 'type': 'numeric', 'format': dash_table.FormatTemplate.money(0)},
            {'name': 'Custo Real', 'id': 'custo_realizado', 'type': 'numeric', 'format': dash_table.FormatTemplate.money(0)},
        ],
        style_cell={'backgroundColor': '#3A3F44', 'color': 'white'}, 
        style_header={'fontWeight': 'bold', 'color': 'white', 'backgroundColor': '#272B30'},
        page_size=5,
    )

    return dbc.Card([
        dbc.CardHeader(html.H4(f"Análise Detalhada: {manager_name}", className="text-light")),
        dbc.CardBody([
            dbc.Row([
                dbc.Col(dcc.Graph(figure=fig_cpi), width=6),
                dbc.Col(dcc.Graph(figure=fig_spi), width=6),
            ], class_name="mb-4 g-3"),
            dbc.Row([ dbc.Col(tasks_table, width=12) ])
        ])
    ])

# --- Funções Auxiliares ---
def calculate_evm_for_manager(df_tasks, df_fluxo, status_date=date.today()):
    total_budget = 150000000 
    manager_budget = df_tasks['custo_provavel'].sum()
    budget_ratio = manager_budget / total_budget if total_budget > 0 else 0
    status_date = pd.to_datetime(status_date)
    df_fluxo['mes_ano_dt'] = pd.to_datetime(df_fluxo['mes_ano'] + '-01')
    pv_df = df_fluxo[df_fluxo['mes_ano_dt'].dt.to_period('M') <= status_date.to_period('M')]
    pv = pv_df['valor_desembolsado'].sum() * budget_ratio
    ac = df_tasks['custo_realizado'].sum()
    df_tasks['valor_agregado'] = (df_tasks['percentual_concluido'].fillna(0) / 100) * df_tasks['custo_provavel']
    ev = df_tasks['valor_agregado'].sum()
    cpi = ev / ac if ac > 0 else 1
    spi = ev / pv if pv > 0 else 1
    return {"CPI": cpi, "SPI": spi}

def create_indicator(value, title, red_threshold, green_threshold):
    fig = go.Figure(go.Indicator(
        mode = "gauge+number", value = value,
        number = {'valueformat': '.2f'},
        title = {'text': title, 'font': {'size': 16}},
        gauge = {
            'axis': {'range': [0.5, 1.5], 'tickwidth': 1, 'tickcolor': "darkblue"},
            'bar': {'color': "#272B30"},
            'steps' : [
                {'range': [0.5, red_threshold], 'color': "#EF4444"},
                {'range': [red_threshold, green_threshold], 'color': "#F59E0B"},
                {'range': [green_threshold, 1.5], 'color': "#22C55E"}],
        }))
    fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', font={'color': "white"}, height=250, margin=dict(t=50, b=10, l=30, r=30))
    return fig