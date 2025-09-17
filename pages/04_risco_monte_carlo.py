import dash
from dash import html, dcc, callback, Input, Output, State
import plotly.express as px
import pandas as pd
from datetime import date
from engines import run_monte_carlo_simulation
import os
import dash_bootstrap_components as dbc # Importa o Bootstrap

dash.register_page(__name__, name="Análise de Risco (Monte Carlo)", path="/simulador-risco")

# --- CONFIGURAÇÕES ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(os.path.dirname(SCRIPT_DIR), 'projeto_unico.db')

# --- LAYOUT DA PÁGINA ---
def layout():
    """Define a estrutura visual da página."""
    return dbc.Container([
        html.H2("Análise de Risco Quantitativa (Simulação de Monte Carlo)"),
        html.P("Esta ferramenta simula o plano do projeto milhares de vezes para prever a probabilidade de diferentes datas de conclusão e custos finais."),
        
        dbc.Card(dbc.CardBody([
            dbc.Row([
                dbc.Col([
                    html.Label("Data de Início do Projeto (Baseline):"),
                    dcc.DatePickerSingle(id='mc-start-date', date=date(2025, 1, 15), display_format='DD/MM/YYYY', className="w-100")
                ], width=4),
                dbc.Col([
                    html.Label("Número de Simulações:"),
                    dcc.Input(id='mc-num-sims', type='number', value=5000, min=100, step=100, className="w-100")
                ], width=4),
                dbc.Col([
                    html.Button('Executar Simulação de Risco', id='mc-run-btn', n_clicks=0, className="w-100", style={'marginTop': '32px'})
                ], width=4),
            ], align="end")
        ]), class_name="mb-4"),
        
        dcc.Loading(id="loading-mc", type="circle", children=html.Div(id='mc-results-output'))
    ], fluid=True)

# --- CALLBACK PARA EXECUTAR A SIMULAÇÃO E MOSTRAR OS RESULTADOS ---
@callback(
    Output('mc-results-output', 'children'),
    Input('mc-run-btn', 'n_clicks'),
    [State('mc-start-date', 'date'), State('mc-num-sims', 'value')],
    prevent_initial_call=True
)
def display_mc_results(n_clicks, start_date, num_sims):
    
    results_df, risk_triggers = run_monte_carlo_simulation(DB_FILE, start_date, num_sims)
    
    if results_df.empty:
        return dbc.Alert("Não foi possível executar a simulação. Verifique se o banco de dados contém tarefas.", color="danger")
    
    # Análise dos resultados
    p50_date = results_df['completion_date'].quantile(0.50).strftime('%d/%m/%Y')
    p90_date = results_df['completion_date'].quantile(0.90).strftime('%d/%m/%Y')
    p50_cost = results_df['total_cost'].quantile(0.50)
    p90_cost = results_df['total_cost'].quantile(0.90)

    # Gráficos
    fig_date = px.histogram(results_df, x='completion_date', nbins=50, title="Distribuição de Possíveis Datas de Conclusão")
    fig_date.update_layout(template="plotly_dark", paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')

    fig_cost = px.histogram(results_df, x='total_cost', nbins=50, title="Distribuição de Possíveis Custos Finais")
    fig_cost.update_layout(template="plotly_dark", paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
    
    df_triggers = pd.DataFrame(list(risk_triggers.items()), columns=['Risco', 'Ocorrências'])
    df_triggers['Frequência'] = (df_triggers['Ocorrências'] / num_sims) * 100
    fig_risks = px.bar(df_triggers.sort_values('Frequência', ascending=True), 
                       x='Frequência', y='Risco', orientation='h',
                       title=f"Drivers de Incerteza: Frequência dos Riscos ({num_sims} Simulações)",
                       text=df_triggers['Frequência'].apply(lambda x: f'{x:.1f}%'))
    fig_risks.update_layout(template="plotly_dark", paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')

    # --- LAYOUT DE SAÍDA CORRIGIDO COM GRÁFICOS LADO A LADO ---
    return html.Div([
        dbc.Row([
            dbc.Col(dbc.Card(dbc.CardBody([
                    html.H4("Previsão de Prazo (P-Value)"),
                    html.P(f"P50 (Cenário Provável): {p50_date}"),
                    html.P(f"P90 (Plano de Contingência): {p90_date}", className="fw-bold text-warning"),
                    html.Small("P90: Temos 90% de confiança de que o projeto terminará até esta data.")
            ])), width=6),
            dbc.Col(dbc.Card(dbc.CardBody([
                    html.H4("Previsão de Custo (P-Value)"),
                    html.P(f"P50 (Cenário Provável): R$ {p50_cost:,.0f}"),
                    html.P(f"P90 (Plano de Contingência): R$ {p90_cost:,.0f}", className="fw-bold text-warning"),
                    html.Small("P90: Temos 90% de confiança de que o custo final não excederá este valor.")
            ])), width=6)
        ], class_name="mb-4"),
        
        dbc.Row([
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_risks)), width=12)
        ], class_name="mb-4"),

        dbc.Row([
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_date)), width=6),
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_cost)), width=6)
        ])
    ])