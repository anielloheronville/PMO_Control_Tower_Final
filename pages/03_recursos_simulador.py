import dash
from dash import html, dcc, dash_table, callback, Input, Output, State
import plotly.express as px
import pandas as pd
import sqlite3
from datetime import date
from engines import run_resource_simulation
import os
import dash_bootstrap_components as dbc

dash.register_page(__name__, name="Simulador de Recursos", path="/simulador-recursos")

# --- CONFIGURAÇÕES ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(os.path.dirname(SCRIPT_DIR), 'projeto_unico.db')
NOME_PROJETO = "Implantação da Mina Principal" 

# --- LAYOUT DA PÁGINA ---
def layout():
    return dbc.Container([
        html.H2(f"Simulador de Cronograma e Recursos - {NOME_PROJETO}"),
        html.P("Avance a simulação para uma data futura para observar os gargalos de recursos e dependências, atualizando o progresso do projeto."),
        
        dbc.Card(dbc.CardBody([
            dbc.Row([
                dbc.Col([
                    html.Label("Simular avanço do projeto para a data:"),
                    dcc.DatePickerSingle(
                        id='sim-date-picker',
                        date=date(2025, 9, 17), # Data atual do contexto
                        className="w-100"
                    ),
                ], width=6),
                dbc.Col([
                    html.Button('Executar Simulação', id='sim-run-btn', n_clicks=0, className="w-100", style={'marginTop': '32px'})
                ], width=6),
            ], align="end")
        ]), class_name="mb-4"),
        
        dcc.Loading(id="loading-sim", type="circle", children=html.Div(id='sim-results-output'))
    ], fluid=True)

# --- CALLBACK PARA ATUALIZAR OS DADOS ---
@callback(
    Output('sim-results-output', 'children'),
    Input('sim-run-btn', 'n_clicks'),
    State('sim-date-picker', 'date'),
    prevent_initial_call=True
)
def display_simulation_results(n_clicks, selected_date):
    
    # 1. Executa o motor de simulação que atualiza o BD
    logs = run_resource_simulation(DB_FILE, selected_date)
    log_text = "\n".join(logs)
    
    # 2. Carrega os dados atualizados do BD para visualização
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    
    # --- QUERY CORRIGIDA ---
    # Especificamos t.id, t.tarefa, e s.status para remover a ambiguidade
    query_aguardando = """
        SELECT t.id, t.tarefa, s.status 
        FROM tarefas t 
        JOIN status_tarefas s ON t.id = s.fk_tarefa_id 
        WHERE s.status LIKE 'Aguardando%'
    """
    df_aguardando = pd.read_sql_query(query_aguardando, conn)
    
    query_recursos = """
        SELECT r.nome_recurso, r.quantidade_disponivel, IFNULL(usage.em_uso, 0) as em_uso
        FROM recursos r
        LEFT JOIN (
            SELECT ar.fk_recurso_id, SUM(ar.quantidade_alocada) as em_uso
            FROM alocacao_recursos ar JOIN status_tarefas st ON ar.fk_tarefa_id = st.fk_tarefa_id
            WHERE st.status = 'Em Andamento' GROUP BY ar.fk_recurso_id
        ) usage ON r.id = usage.fk_recurso_id
    """
    df_recursos = pd.read_sql_query(query_recursos, conn)
    conn.close()
    
    df_recursos['disponivel'] = df_recursos['quantidade_disponivel'] - df_recursos['em_uso']

    # 3. Gera os componentes visuais
    fig_utilizacao = px.bar(df_recursos, x='nome_recurso', y=['em_uso', 'disponivel'], 
                            title="Utilização de Recursos (Em Uso vs. Disponível)",
                            labels={'value': 'Quantidade', 'variable': 'Status', 'nome_recurso': 'Recurso'},
                            barmode='stack', template='plotly_dark')
    fig_utilizacao.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')

    tabela_aguardando = dash_table.DataTable(
        data=df_aguardando.to_dict('records'),
        columns=[{'name': i.replace("_", " ").title(), 'id': i} for i in df_aguardando.columns],
        style_cell={'backgroundColor': '#3A3F44', 'color': 'white'},
        style_header={'fontWeight': 'bold'},
        style_data_conditional=[
            {'if': {'filter_query': '{status} = "Aguardando Recursos"'}, 'backgroundColor': '#B45309', 'color': 'white'},
            {'if': {'filter_query': '{status} = "Aguardando Dependências"'}, 'backgroundColor': '#991B1B', 'color': 'white'},
        ]
    )

    kpis = df_aguardando.groupby('status')['id'].count()
    
    # 4. Retorna o layout APRIMORADO com os cards de KPI lado a lado com o Log
    return html.Div([
        dbc.Row([
            dbc.Col(
                dbc.Card([
                    dbc.CardHeader("Log da Simulação"),
                    dbc.CardBody(dcc.Textarea(value=log_text, style={'width': '100%', 'height': '200px', 'fontSize': '12px'}, disabled=True))
                ]),
                width=8
            ),
            dbc.Col([
                dbc.Card(dbc.CardBody([
                    html.H5("Aguardando Recursos", className='kpi-title'),
                    html.H3(kpis.get('Aguardando Recursos', 0), className='kpi-value')
                ]), className="mb-3"),
                dbc.Card(dbc.CardBody([
                    html.H5("Aguardando Dependências", className='kpi-title'),
                    html.H3(kpis.get('Aguardando Dependências', 0), className='kpi-value')
                ]))
            ], width=4),
        ], class_name="mb-4"),
        
        dbc.Row([
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_utilizacao)), width=12)
        ], class_name="mb-4"),
        
        dbc.Row([
            dbc.Col(dbc.Card([dbc.CardHeader("Tarefas em Espera"), dbc.CardBody(tabela_aguardando)]), width=12)
        ])
    ])