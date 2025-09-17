import dash
from dash import html, dcc, callback, Input, Output
import plotly.express as px
import pandas as pd
import sqlite3
import os
import dash_bootstrap_components as dbc
from datetime import timedelta

dash.register_page(__name__, name="Cronograma Detalhado (Gantt)", path="/gantt")

# --- CONFIGURAÇÕES ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(os.path.dirname(SCRIPT_DIR), 'projeto_unico.db')

# --- LAYOUT DA PÁGINA ---
def layout():
    return dbc.Container([
        html.H2("Cronograma Detalhado: Baseline, Realizado e Desvios"),
        html.P("Compare o cronograma planejado com a execução real e analise os desvios de prazo diretamente no gráfico."),
        dcc.Location(id='url-gantt', refresh=False),
        html.Hr(),
        dcc.Loading(type="circle", children=[
            dcc.Graph(id='gantt-chart-detalhado', style={'height': '80vh'})
        ])
    ], fluid=True)

# --- CALLBACK PARA GERAR O GRÁfico DE GANTT APRIMORADO ---
@callback(
    Output('gantt-chart-detalhado', 'figure'),
    Input('url-gantt', 'pathname')
)
def update_detailed_gantt(pathname):
    # 1. Carregar dados
    conn = sqlite3.connect(DB_FILE)
    query = "SELECT t.*, s.status, s.percentual_concluido, s.data_inicio_realizada, s.data_fim_realizada FROM tarefas t LEFT JOIN status_tarefas s ON t.id = s.fk_tarefa_id"
    df = pd.read_sql_query(query, conn)
    conn.close()

    # Limpeza e conversão de dados
    for col in ['data_inicio_planejada', 'data_fim_planejada', 'data_inicio_realizada', 'data_fim_realizada']:
        df[col] = pd.to_datetime(df[col], errors='coerce')
    df['status'].fillna('Planejada', inplace=True)
    df['percentual_concluido'].fillna(0, inplace=True)

    # Calcular os desvios de datas
    df['desvio_inicio'] = (df['data_inicio_realizada'] - df['data_inicio_planejada']).dt.days
    df['desvio_fim'] = (df['data_fim_realizada'] - df['data_fim_planejada']).dt.days

    # 2. Preparar dados para o Gantt
    gantt_data = []
    for _, row in df.iterrows():
        desvio_i = row['desvio_inicio']
        desvio_f = row['desvio_fim']
        desvio_inicio_str = f"{desvio_i:+.0f} dias ({'Atraso' if desvio_i > 0 else 'Adiantamento' if desvio_i < 0 else 'No Prazo'})" if pd.notna(desvio_i) else "---"
        desvio_fim_str = f"{desvio_f:+.0f} dias ({'Atraso' if desvio_f > 0 else 'Adiantamento' if desvio_f < 0 else 'No Prazo'})" if pd.notna(desvio_f) else "---"

        # Barra do Planejado (Baseline)
        gantt_data.append(dict(
            Task=row['tarefa'], Start=row['data_inicio_planejada'], Finish=row['data_fim_planejada'], 
            Description=f"Planejado (Baseline)", Color='Planejado',
            inicio_plan=row['data_inicio_planejada'], fim_plan=row['data_fim_planejada'],
            inicio_real=row['data_inicio_realizada'], fim_real=row['data_fim_realizada'],
            desvio_inicio=desvio_inicio_str, desvio_fim=desvio_fim_str
        ))
        
        # Barra do Realizado/Previsto
        if pd.notna(row['data_inicio_realizada']):
            end_date_real = row['data_fim_realizada'] if pd.notna(row['data_fim_realizada']) else row['data_fim_planejada']
            gantt_data.append(dict(
                Task=row['tarefa'], Start=row['data_inicio_realizada'], Finish=end_date_real,
                Description=f"{row['status']} ({row['percentual_concluido']}%)", Color=row['status'],
                inicio_plan=row['data_inicio_planejada'], fim_plan=row['data_fim_planejada'],
                inicio_real=row['data_inicio_realizada'], fim_real=row['data_fim_realizada'],
                desvio_inicio=desvio_inicio_str, desvio_fim=desvio_fim_str
            ))

    gantt_df = pd.DataFrame(gantt_data)
    for col in ['inicio_real', 'fim_real']:
        gantt_df[col] = gantt_df[col].dt.strftime('%d/%m/%Y').fillna('---')

    # 3. Criar o Gráfico de Gantt
    fig = px.timeline(
        gantt_df, x_start="Start", x_end="Finish", y="Task", color="Color",
        custom_data=['Description', 'inicio_plan', 'fim_plan', 'inicio_real', 'fim_real', 'desvio_inicio', 'desvio_fim']
    )

    # 4. Aprimorar o Estilo e o Tooltip
    fig.update_traces(
        hovertemplate=(
            "<b>%{y}</b><br>" +
            "Status: %{customdata[0]}<br>" +
            "<br><b>Planejado (Baseline):</b><br>" +
            "Início: %{customdata[1]|%d/%m/%Y}<br>" +
            "Fim: %{customdata[2]|%d/%m/%Y}<br>" +
            "<br><b>Realizado:</b><br>" +
            "Início: %{customdata[3]}<br>" +
            "Fim: %{customdata[4]}" +
            "<br>--------------------<br>" +
            "<b>Desvio Início:</b> %{customdata[5]}<br>" +
            "<b>Desvio Fim:</b> %{customdata[6]}" +
            "<extra></extra>"
        )
    )

    fig.update_yaxes(autorange="reversed")
    fig.update_layout(
        title_text="Cronograma: Baseline vs. Realizado/Previsto com Análise de Desvio",
        template='plotly_dark', paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='#334155', font_color='white',
        xaxis=dict(title='Linha do Tempo do Projeto', gridcolor='#475569'),
        yaxis=dict(title='', gridcolor='#475569'),
        legend=dict(title="Legenda", orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        
        # --- NOVO: Força a cor de fundo do tooltip para azul padrão ---
        hoverlabel=dict(
            bgcolor="#3B82F6",  # Azul padrão
            font_size=14,
            font_family="sans-serif",
            bordercolor="rgba(255, 255, 255, 0.8)"
        )
    )

    return fig