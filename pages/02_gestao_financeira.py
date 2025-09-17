import dash
from dash import html, dcc, callback, Input, Output, State
import plotly.express as px
import pandas as pd
import sqlite3
from datetime import date, datetime
from engines import calculate_evm
import os

# Registra a página na aplicação Dash
dash.register_page(__name__, name="Gestão Financeira (EVM)", path="/financeiro")

# --- CONFIGURAÇÕES E CAMINHO ABSOLUTO PARA O BANCO DE DADOS ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(os.path.dirname(SCRIPT_DIR), 'projeto_unico.db')
NOME_PROJETO = "Implantação da Mina Principal" 

def load_financial_data():
    """
    Carrega e une os dados do plano (tarefas) com o progresso (status_tarefas)
    para a montagem dos gráficos.
    """
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    
    # Query que une o plano (baseline) com o progresso dinâmico
    query_tarefas_full = """
        SELECT 
            t.id, t.fase, t.tarefa, t.tipo_custo, t.custo_provavel,
            s.status, s.data_inicio_realizada, s.data_fim_realizada, 
            s.custo_realizado, s.percentual_concluido
        FROM tarefas t 
        LEFT JOIN status_tarefas s ON t.id = s.fk_tarefa_id
    """
    df_tarefas = pd.read_sql_query(query_tarefas_full, conn)
    
    # Carrega o fluxo de caixa planejado
    df_fluxo = pd.read_sql_query("SELECT * FROM fluxo_caixa_planejado", conn)
    
    conn.close()
    return df_tarefas, df_fluxo

# --- LAYOUT DA PÁGINA (COMO FUNÇÃO PARA EVITAR LOOP DE RECARREGAMENTO) ---
def layout():
    return html.Div([
        html.H2(f"Análise Financeira Avançada (EVM) - {NOME_PROJETO}"),
        html.P("Utilize o Gerenciamento de Valor Agregado para avaliar a performance de custo e prazo do projeto em uma data específica."),
        
        # Painel de Controles
        html.Div(className='row', style={'alignItems': 'center', 'padding': '10px 20px', 'backgroundColor': '#334155', 'borderRadius': '8px'}, children=[
            html.Div(className='six columns', children=[
                html.Label("Selecione a Data de Status para Análise:"),
                dcc.DatePickerSingle(
                    id='evm-date-picker', 
                    date=date(2025, 9, 17), # Data atual do nosso contexto
                    display_format='DD/MM/YYYY',
                    min_date_allowed=date(2025, 1, 1),
                    max_date_allowed=date(2028, 12, 31),
                )
            ]),
            html.Div(className='six columns', children=[
                html.Button('Analisar Performance', id='evm-run-btn', n_clicks=0, style={'marginTop': '25px', 'width': '100%'})
            ]),
        ]),
        html.Hr(),
        
        # Área de Resultados
        dcc.Loading(id="loading-evm", type="default", children=html.Div(id='evm-results-output'))
    ])

# --- CALLBACK PARA ATUALIZAR OS DADOS ---
@callback(
    Output('evm-results-output', 'children'),
    Input('evm-run-btn', 'n_clicks'),
    State('evm-date-picker', 'date'),
    prevent_initial_call=True
)
def display_evm_results(n_clicks, status_date):
    
    # 1. Calcula as métricas de EVM usando o motor de análise
    evm_data = calculate_evm(DB_FILE, status_date)
    
    # 2. Carrega os dados brutos para os gráficos
    df_tarefas, df_fluxo = load_financial_data()

    # 3. Prepara dados e gera os gráficos
    
    # Gráfico de Fluxo de Caixa (Curva S de Custo)
    df_fluxo['mes_ano_dt'] = pd.to_datetime(df_fluxo['mes_ano'] + '-01')
    df_fluxo = df_fluxo.sort_values('mes_ano_dt')
    df_fluxo['PV_acumulado'] = df_fluxo['valor_desembolsado'].cumsum()
    
    df_tarefas['data_inicio_realizada'] = pd.to_datetime(df_tarefas['data_inicio_realizada'])
    df_tarefas_real = df_tarefas.dropna(subset=['data_inicio_realizada', 'custo_realizado'])
    
    if not df_tarefas_real.empty:
        df_tarefas_real['mes_ano_real'] = df_tarefas_real['data_inicio_realizada'].dt.to_period('M').astype(str)
        ac_mensal = df_tarefas_real.groupby('mes_ano_real')['custo_realizado'].sum().reset_index()
        ac_mensal = ac_mensal.sort_values('mes_ano_real')
        ac_mensal['AC_acumulado'] = ac_mensal['custo_realizado'].cumsum()
        ac_mensal['mes_ano_dt'] = pd.to_datetime(ac_mensal['mes_ano_real'] + '-01')
    else:
        ac_mensal = pd.DataFrame(columns=['mes_ano_dt', 'AC_acumulado'])

    fig_cash_flow = px.line(df_fluxo, x='mes_ano_dt', y='PV_acumulado', title="Curva S: Planejado (PV) vs. Realizado (AC)", labels={'y': 'Custo Acumulado', 'x': 'Data'})
    fig_cash_flow.update_traces(name='Valor Planejado (PV)', showlegend=True)
    fig_cash_flow.add_scatter(x=ac_mensal['mes_ano_dt'], y=ac_mensal['AC_acumulado'], mode='lines', name='Custo Real (AC)', line=dict(color='#EF4444'))
    fig_cash_flow.update_layout(template="plotly_dark", paper_bgcolor='rgba(0,0,0,0)', legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01))
    
    # Gráfico CAPEX vs OPEX
    capex_opex_plan = df_tarefas.groupby('tipo_custo')['custo_provavel'].sum()
    fig_capex = px.pie(capex_opex_plan, values=capex_opex_plan.values, names=capex_opex_plan.index, 
                       title="Orçamento por Tipo de Custo", hole=0.4)
    fig_capex.update_layout(template="plotly_dark", paper_bgcolor='rgba(0,0,0,0)')

    # 4. Monta o layout de saída com KPIs e gráficos
    return html.Div([
        # Linha de KPIs
        html.Div(className='row', children=[
            html.Div(className='kpi-card', style={'width': '18%', 'borderColor': '#3B82F6'}, children=[html.H5("CPI", className='kpi-title'), html.H3(f"{evm_data['CPI']:.2f}", className='kpi-value', style={'color': '#60A5FA' if evm_data['CPI'] >= 1 else '#F87171'})]),
            html.Div(className='kpi-card', style={'width': '18%', 'borderColor': '#3B82F6'}, children=[html.H5("SPI", className='kpi-title'), html.H3(f"{evm_data['SPI']:.2f}", className='kpi-value', style={'color': '#60A5FA' if evm_data['SPI'] >= 1 else '#F87171'})]),
            html.Div(className='kpi-card', style={'width': '18%'}, children=[html.H5("Valor Agregado (EV)", className='kpi-title'), html.H3(f"R$ {evm_data['EV']/1e6:.2f} M", className='kpi-value')]),
            html.Div(className='kpi-card', style={'width': '18%'}, children=[html.H5("Custo Real (AC)", className='kpi-title'), html.H3(f"R$ {evm_data['AC']/1e6:.2f} M", className='kpi-value')]),
            html.Div(className='kpi-card', style={'width': '18%'}, children=[html.H5("Valor Planejado (PV)", className='kpi-title'), html.H3(f"R$ {evm_data['PV']/1e6:.2f} M", className='kpi-value')]),
        ]),
        html.Div([
            html.Small("CPI (Índice de Custo) > 1 = Bom (abaixo do custo) | SPI (Índice de Prazo) > 1 = Bom (adiantado)", style={'textAlign': 'center', 'display': 'block', 'marginTop': '-10px', 'fontStyle': 'italic'})
        ]),
        html.Hr(),
        # Linha de Gráficos
        html.Div(className='row', children=[
            html.Div(className='eight columns chart-container', children=dcc.Graph(figure=fig_cash_flow)),
            html.Div(className='four columns chart-container', children=dcc.Graph(figure=fig_capex))
        ])
    ])