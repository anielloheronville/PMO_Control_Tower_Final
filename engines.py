import pandas as pd
import sqlite3
import numpy as np
from datetime import datetime, timedelta
from sklearn.linear_model import LinearRegression
import os

# --- CAMINHO ABSOLUTO PARA O BANCO DE DADOS ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(SCRIPT_DIR, 'projeto_unico.db')

# ==============================================================================
# MÓDULO 1: SIMULADOR DE RECURSOS E CRONOGRAMA
# ==============================================================================
def run_resource_simulation(db_file, current_date_str):
    conn = sqlite3.connect(db_file)
    current_date = pd.to_datetime(current_date_str)
    logs = [f"--- Simulação para a data: {current_date.strftime('%d/%m/%Y')} ---"]

    df_tarefas = pd.read_sql_query("SELECT * FROM tarefas", conn, index_col='id')
    df_status = pd.read_sql_query("SELECT * FROM status_tarefas", conn, index_col='fk_tarefa_id')
    df_projeto = df_tarefas.join(df_status)
    df_recursos = pd.read_sql_query("SELECT * FROM recursos", conn, index_col='id')
    df_alocacao = pd.read_sql_query("SELECT * FROM alocacao_recursos", conn)

    for col in ['data_inicio_planejada', 'data_fim_planejada', 'data_inicio_realizada', 'data_fim_realizada']:
        df_projeto[col] = pd.to_datetime(df_projeto[col], errors='coerce')

    for task_id, task in df_projeto[df_projeto['status'] == 'Em Andamento'].iterrows():
        if pd.notna(task['data_fim_realizada']) and task['data_fim_realizada'] <= current_date:
            df_projeto.loc[task_id, 'status'] = 'Concluída'
            df_projeto.loc[task_id, 'percentual_concluido'] = 100
            logs.append(f"[CONCLUÍDA] Tarefa {task_id}: '{task['tarefa']}' foi concluída.")

    houve_mudanca = True
    while houve_mudanca:
        houve_mudanca = False
        tasks_em_andamento = df_projeto[df_projeto['status'] == 'Em Andamento']
        alocacao_em_andamento = df_alocacao[df_alocacao['fk_tarefa_id'].isin(tasks_em_andamento.index)]
        df_usage = alocacao_em_andamento.groupby('fk_recurso_id')['quantidade_alocada'].sum().reset_index(name='em_uso').set_index('fk_recurso_id')

        candidatas = df_projeto[df_projeto['status'].isin(['Planejada', 'Aguardando Dependências', 'Aguardando Recursos'])]
        
        for task_id, task in candidatas.iterrows():
            if task['data_inicio_planejada'] > current_date: continue

            deps_ids = [int(d.strip()) for d in str(task['dependencias']).split(',') if d.strip()]
            if deps_ids:
                dep_statuses = df_projeto.loc[deps_ids, 'status'].unique()
                if not all(s == 'Concluída' for s in dep_statuses):
                    if df_projeto.loc[task_id, 'status'] != 'Aguardando Dependências':
                        df_projeto.loc[task_id, 'status'] = 'Aguardando Dependências'
                        logs.append(f"[ESPERA] Tarefa {task_id}: Aguardando dependências {deps_ids}.")
                    continue

            required_res = df_alocacao[df_alocacao['fk_tarefa_id'] == task_id]
            resources_ok = True
            if not required_res.empty:
                for _, req in required_res.iterrows():
                    res_id, qty_req = req['fk_recurso_id'], req['quantidade_alocada']
                    em_uso = df_usage.loc[res_id, 'em_uso'] if res_id in df_usage.index else 0
                    disponivel = df_recursos.loc[res_id, 'quantidade_disponivel'] - em_uso
                    if qty_req > disponivel:
                        if df_projeto.loc[task_id, 'status'] != 'Aguardando Recursos':
                            df_projeto.loc[task_id, 'status'] = 'Aguardando Recursos'
                            logs.append(f"[ESPERA] Tarefa {task_id}: Aguardando recurso '{df_recursos.loc[res_id, 'nome_recurso']}'.")
                        resources_ok = False; break
            if not resources_ok: continue

            df_projeto.loc[task_id, 'status'] = 'Em Andamento'
            df_projeto.loc[task_id, 'data_inicio_realizada'] = current_date
            houve_mudanca = True
            
            duracao_planejada = task['duracao_provavel_d']
            recursos_alocados = required_res.merge(df_recursos, left_on='fk_recurso_id', right_on='id')
            recursos_humanos = recursos_alocados[recursos_alocados['tipo'] == 'Humano']
            avg_prod = recursos_humanos['fator_produtividade'].mean() if not recursos_humanos.empty else 1.0
            
            duracao_real = duracao_planejada / avg_prod
            data_fim_real = current_date + timedelta(days=duracao_real)
            df_projeto.loc[task_id, 'data_fim_realizada'] = data_fim_real
            
            logs.append(f"[INICIADA] Tarefa {task_id}: '{task['tarefa']}'. Fim previsto: {data_fim_real.strftime('%Y-%m-%d')}.")
            break

    cursor = conn.cursor()
    for task_id, task in df_projeto.iterrows():
        cursor.execute("""
            UPDATE status_tarefas SET status = ?, percentual_concluido = ?, data_inicio_realizada = ?, data_fim_realizada = ?
            WHERE fk_tarefa_id = ? """, (
                task['status'], task['percentual_concluido'],
                task['data_inicio_realizada'].strftime('%Y-%m-%d') if pd.notna(task['data_inicio_realizada']) else None,
                task['data_fim_realizada'].strftime('%Y-%m-%d') if pd.notna(task['data_fim_realizada']) else None,
                task_id
            ))
    conn.commit()
    conn.close()
    logs.append("--- Simulação Concluída. ---")
    return logs

# ==============================================================================
# MÓDULO 2: GESTÃO DE VALOR AGREGADO (EVM)
# ==============================================================================
def calculate_evm(db_file, status_date_str):
    conn = sqlite3.connect(db_file)
    status_date = pd.to_datetime(status_date_str)
    query = """
    SELECT t.custo_provavel, t.data_inicio_planejada, t.data_fim_planejada,
           s.status, s.custo_realizado, s.percentual_concluido
    FROM tarefas t LEFT JOIN status_tarefas s ON t.id = s.fk_tarefa_id
    """
    df_projeto = pd.read_sql_query(query, conn)
    df_fluxo_caixa = pd.read_sql_query("SELECT * FROM fluxo_caixa_planejado", conn)
    conn.close()

    df_fluxo_caixa['mes_ano_dt'] = pd.to_datetime(df_fluxo_caixa['mes_ano'] + '-01')
    pv_df = df_fluxo_caixa[df_fluxo_caixa['mes_ano_dt'].dt.to_period('M') <= status_date.to_period('M')]
    pv = pv_df['valor_desembolsado'].sum()

    ac = df_projeto['custo_realizado'].sum()
    df_projeto['valor_agregado_tarefa'] = (df_projeto['percentual_concluido'].fillna(0) / 100) * df_projeto['custo_provavel']
    ev = df_projeto['valor_agregado_tarefa'].sum()

    cpi = ev / ac if ac > 0 else 0
    spi = ev / pv if pv > 0 else 0
    budget_at_completion = df_projeto['custo_provavel'].sum()
    return {"PV": pv, "AC": ac, "EV": ev, "CPI": cpi, "SPI": spi, "BudgetAtCompletion": budget_at_completion}

# ==============================================================================
# MÓDULO 3: SIMULAÇÃO DE MONTE CARLO
# ==============================================================================
def run_monte_carlo_simulation(db_file, project_start_date_str, num_simulations=1000):
    conn = sqlite3.connect(db_file)
    df_tasks = pd.read_sql_query("SELECT * FROM tarefas", conn)
    df_risks = pd.read_sql_query("SELECT * FROM eventos_risco", conn)
    conn.close()

    if df_tasks.empty: return pd.DataFrame(), {}
    project_start_date = pd.to_datetime(project_start_date_str)
    simulation_results, risk_trigger_counts = [], {risk['evento']: 0 for _, risk in df_risks.iterrows()}

    for i in range(num_simulations):
        sim_durations = np.random.triangular(df_tasks['duracao_otimista_d'], df_tasks['duracao_provavel_d'], df_tasks['duracao_pessimista_d'])
        sim_costs = np.random.triangular(df_tasks['custo_otimista'], df_tasks['custo_provavel'], df_tasks['custo_pessimista'])
        
        for _, risk in df_risks.iterrows():
            if np.random.random() < risk['probabilidade']:
                risk_trigger_counts[risk['evento']] += 1
                task_ids_affected = [int(i.strip()) for i in risk['tarefas_afetadas'].split(',')]
                indices_to_update = df_tasks[df_tasks['id'].isin(task_ids_affected)].index
                if risk['impacto_tipo'] == 'ADD_DIAS': sim_durations[indices_to_update] += risk['impacto_valor']
                sim_costs[indices_to_update] += risk['impacto_custo_add']
        
        task_end_dates = {}
        tasks_remaining = list(df_tasks['id'])
        max_loops, loop_count = len(df_tasks) + 5, 0
        while tasks_remaining and loop_count < max_loops:
            processed_this_loop = []
            for task_id in tasks_remaining:
                task = df_tasks[df_tasks['id'] == task_id].iloc[0]
                deps_ids = [int(d.strip()) for d in str(task['dependencias']).split(',') if d.strip()]
                if all(d_id in task_end_dates for d_id in deps_ids):
                    start_date = project_start_date if not deps_ids else max(task_end_dates[d_id] for d_id in deps_ids)
                    end_date = start_date + timedelta(days=sim_durations[task.name])
                    task_end_dates[task_id] = end_date
                    processed_this_loop.append(task_id)
            if not processed_this_loop and tasks_remaining: raise Exception(f"Dependência circular detectada.")
            tasks_remaining = [t for t in tasks_remaining if t not in processed_this_loop]; loop_count += 1
        
        simulation_results.append({'completion_date': max(task_end_dates.values()), 'total_cost': sum(sim_costs)})
    return pd.DataFrame(simulation_results), risk_trigger_counts

# ==============================================================================
# MÓDULO 4: PREDITOR ML
# ==============================================================================
def train_and_predict_completion(db_file):
    conn = sqlite3.connect(db_file)
    query = "SELECT t.*, s.status, s.data_inicio_realizada, s.data_fim_realizada FROM tarefas t LEFT JOIN status_tarefas s ON t.id = s.fk_tarefa_id"
    df = pd.read_sql_query(query, conn)
    conn.close()

    for col in ['data_inicio_realizada', 'data_fim_realizada', 'data_fim_planejada', 'data_inicio_planejada']:
        df[col] = pd.to_datetime(df[col], errors='coerce')

    df_train = df[df['status'] == 'Concluída'].copy()
    if len(df_train) < 2: return "Dados Insuficientes", "São necessárias pelo menos 2 tarefas concluídas."

    df_train['desvio_real_dias'] = (df_train['data_fim_realizada'] - df_train['data_fim_planejada']).dt.days
    features, target = ['duracao_provavel_d', 'custo_provavel'], 'desvio_real_dias'
    
    X_train = df_train[features]; y_train = df_train[target].fillna(0)
    model = LinearRegression(); model.fit(X_train, y_train)

    df_predict = df[df['status'] != 'Concluída']
    predicted_delays = model.predict(df_predict[features])

    desvio_total = df_train['desvio_real_dias'].sum() + predicted_delays.sum()
    data_final_prevista = df['data_fim_planejada'].max() + timedelta(days=desvio_total)
    
    return data_final_prevista.strftime('%d/%m/%Y'), f"Desvio total estimado: {desvio_total:.0f} dias"