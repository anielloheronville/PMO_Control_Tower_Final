import sqlite3
import os

# Define o nome do arquivo do banco de dados final
DB_FILE = 'projeto_unico.db'

def create_database_structure(conn):
    """
    Cria a estrutura de tabelas final e consolidada para o Control Tower.
    """
    c = conn.cursor()
    # Apaga tabelas existentes para garantir uma criação limpa e na ordem correta
    for table in ['fluxo_caixa_planejado', 'eventos_risco', 'alocacao_recursos', 'recursos', 'status_tarefas', 'tarefas', 'portfolio', 'gerentes']:
        c.execute(f"DROP TABLE IF EXISTS {table}")

    # Tabela para a equipe de gestão
    c.execute("""
    CREATE TABLE gerentes (
        id INTEGER PRIMARY KEY,
        nome_gerente TEXT NOT NULL,
        area TEXT
    )""")

    # Tabela de Portfólio (para dados de alto nível do projeto)
    c.execute("""
    CREATE TABLE portfolio (
        id INTEGER PRIMARY KEY,
        nome_projeto TEXT NOT NULL,
        codigo_projeto TEXT UNIQUE,
        fk_gerente_id INTEGER,
        orcamento_aprovado REAL,
        status_geral TEXT,
        FOREIGN KEY (fk_gerente_id) REFERENCES gerentes (id)
    )""")

    # Tabela 'tarefas' (O Plano Baseline Aprovado) com responsabilidade de gerente
    c.execute("""
    CREATE TABLE tarefas (
        id INTEGER PRIMARY KEY, fase TEXT, tarefa TEXT, tipo_custo TEXT,
        data_inicio_planejada TEXT, data_fim_planejada TEXT,
        duracao_otimista_d INTEGER, duracao_provavel_d INTEGER, duracao_pessimista_d INTEGER,
        custo_otimista REAL, custo_provavel REAL, custo_pessimista REAL,
        dependencias TEXT, prioridade TEXT, caminho_critico TEXT,
        fk_gerente_responsavel_id INTEGER,
        FOREIGN KEY (fk_gerente_responsavel_id) REFERENCES gerentes (id)
    )""")

    # Tabela 'status_tarefas' (O Progresso Dinâmico e Real do Projeto)
    c.execute("""
    CREATE TABLE status_tarefas (
        id INTEGER PRIMARY KEY AUTOINCREMENT, fk_tarefa_id INTEGER NOT NULL,
        status TEXT DEFAULT 'Planejada', percentual_concluido REAL DEFAULT 0,
        data_inicio_realizada TEXT, data_fim_realizada TEXT, custo_realizado REAL DEFAULT 0,
        FOREIGN KEY (fk_tarefa_id) REFERENCES tarefas (id)
    )""")
    
    # Tabelas de suporte
    c.execute("CREATE TABLE recursos (id INTEGER PRIMARY KEY, nome_recurso TEXT, tipo TEXT, quantidade_disponivel INTEGER, fator_produtividade REAL)")
    c.execute("CREATE TABLE alocacao_recursos (fk_tarefa_id INTEGER, fk_recurso_id INTEGER, quantidade_alocada INTEGER)")
    c.execute("CREATE TABLE eventos_risco (id INTEGER PRIMARY KEY, evento TEXT, probabilidade REAL, impacto_tipo TEXT, impacto_valor REAL, impacto_custo_add REAL, tarefas_afetadas TEXT)")
    c.execute("CREATE TABLE fluxo_caixa_planejado (mes_ano TEXT PRIMARY KEY, valor_desembolsado REAL)")
    
    print("Estrutura do banco de dados final criada com sucesso.")

def populate_initial_data(conn):
    """
    Popula todas as tabelas com um conjunto de dados rico, detalhado e interconectado.
    """
    cur = conn.cursor()
    
    # 1. Popula a Equipe de Gestão
    gerentes = [
        (1, 'Ana Costa', 'Diretora do Projeto'),
        (2, 'Bruno Lima', 'Gerente de Meio Ambiente e Licenciamento'),
        (3, 'Carlos Dias', 'Gerente de Engenharia'),
        (4, 'Daniela Alves', 'Gerente de Construção Civil'),
        (5, 'Eduardo Santos', 'Gerente de Montagem Eletromecânica'),
        (6, 'Fabiana Melo', 'Gerente de Suprimentos (Procurement)'),
        (7, 'Gustavo Borges', 'Gerente de Comissionamento e Partida'),
        (8, 'Helena Matos', 'Gerente Financeiro e de Contratos'),
        (9, 'Igor Neves', 'Gerente de Planejamento e Controle'),
        (10, 'Joana Cruz', 'Gerente de RH e Mobilização')
    ]
    cur.executemany("INSERT INTO gerentes VALUES (?,?,?)", gerentes)

    # 2. Popula o Projeto Principal, associando à Diretora
    cur.execute("INSERT INTO portfolio VALUES (1, 'Implantação da Mina Principal', 'MIN-001', 1, 150000000, 'Em Execução')")
    
    # 3. Popula o Plano Baseline de Tarefas (início em 2024) e atribui um gerente responsável para cada
    tarefas_baseline = [
        # id, fase, tarefa, tipo_custo, inicio_p, fim_p, d_ot, d_pr, d_pe, c_ot, c_pr, c_pe, deps, prior, crit, fk_gerente_id
        (101, 'Engenharia', 'Eng. Detalhe - Civil/Estruturas', 'CAPEX', '2024-01-15', '2024-06-13', 140, 150, 180, 1.8e6, 2.0e6, 2.5e6, '', 'Crítica', 'Sim', 3),
        (102, 'Engenharia', 'Eng. Detalhe - Mecânica/Tubulação', 'CAPEX', '2024-02-15', '2024-07-15', 130, 150, 190, 2.0e6, 2.2e6, 2.8e6, '101', 'Crítica', 'Sim', 3),
        (103, 'Engenharia', 'Eng. Detalhe - Elétrica/Automação', 'CAPEX', '2024-03-01', '2024-08-15', 140, 160, 200, 1.8e6, 2.0e6, 2.6e6, '101', 'Crítica', 'Sim', 3),
        (104, 'Planejamento', 'Obtenção de Licença de Instalação (LI)', 'CAPEX', '2024-02-01', '2024-11-28', 240, 300, 400, 0.5e6, 0.7e6, 1.2e6, '101', 'Crítica', 'Sim', 2),
        (201, 'Suprimentos', 'Aquisição Britador e Moinhos', 'CAPEX', '2024-07-16', '2025-05-12', 250, 300, 400, 38e6, 40e6, 45e6, '102', 'Crítica', 'Não', 6),
        (202, 'Suprimentos', 'Aquisição Estruturas Metálicas', 'CAPEX', '2024-08-16', '2025-02-11', 150, 180, 220, 9e6, 10.5e6, 13e6, '102', 'Alta', 'Não', 6),
        (203, 'Suprimentos', 'Aquisição Elétrica e Transf.', 'CAPEX', '2024-08-16', '2025-04-13', 200, 240, 300, 10e6, 12e6, 15e6, '103', 'Alta', 'Não', 6),
        (204, 'Suprimentos', 'Contratação Montadora', 'CAPEX', '2025-01-15', '2025-04-14', 70, 90, 120, 0.2e6, 0.3e6, 0.4e6, '102,103', 'Crítica', 'Sim', 6),
        (301, 'Infraestrutura', 'Mobilização e Canteiro', 'CAPEX', '2024-11-29', '2025-02-27', 80, 90, 110, 2.8e6, 3.0e6, 3.8e6, '104', 'Crítica', 'Sim', 10),
        (302, 'Construção Civil', 'Terraplanagem Site Usina', 'CAPEX', '2025-02-28', '2025-06-28', 100, 120, 150, 4.5e6, 5.0e6, 6.5e6, '301', 'Crítica', 'Sim', 4),
        (303, 'Construção Civil', 'Fundações Britador Primário', 'CAPEX', '2025-06-29', '2025-09-17', 70, 80, 100, 2.2e6, 2.5e6, 3.1e6, '302', 'Crítica', 'Sim', 4),
        (304, 'Construção Civil', 'Edifício Moagem', 'CAPEX', '2025-06-29', '2025-11-26', 130, 150, 190, 7e6, 8.0e6, 10e6, '302', 'Crítica', 'Sim', 4),
        (401, 'Montagem', 'Montagem Estruturas Metálicas', 'CAPEX', '2025-11-27', '2026-03-27', 100, 120, 160, 3.5e6, 4.0e6, 5.2e6, '304,202', 'Crítica', 'Sim', 5),
        (402, 'Montagem', 'Montagem Britador Primário', 'CAPEX', '2025-09-18', '2025-11-17', 50, 60, 80, 1.0e6, 1.2e6, 1.5e6, '303,201', 'Crítica', 'Sim', 5),
        (501, 'Comissionamento', 'Testes Elétricos (Frio)', 'OPEX', '2026-04-01', '2026-06-15', 60, 75, 90, 0.4e6, 0.6e6, 0.9e6, '401', 'Crítica', 'Sim', 7),
        (502, 'Comissionamento', 'Partida com Carga (Ramp-up)', 'OPEX', '2026-06-16', '2026-07-31', 35, 45, 60, 1.2e6, 1.5e6, 2.2e6, '402,501', 'Crítica', 'Sim', 7)
    ]
    cur.executemany("INSERT INTO tarefas VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", tarefas_baseline)

    # 4. Popula o Status Inicial das Tarefas (Foto do projeto em 17/09/2025)
    status_inicial = [
        (101, 'Concluída', 100, '2024-01-15', '2024-06-20', 2200000), (102, 'Concluída', 100, '2024-02-15', '2024-07-20', 2400000),
        (103, 'Concluída', 100, '2024-03-01', '2024-08-20', 2100000), (104, 'Concluída', 100, '2024-02-01', '2024-12-15', 750000),
        (201, 'Em Andamento', 80, '2024-07-18', None, 32000000), (202, 'Em Andamento', 95, '2024-08-18', None, 10000000),
        (203, 'Em Andamento', 70, '2024-08-18', None, 8500000), (204, 'Concluída', 100, '2025-01-15', '2025-04-20', 320000),
        (301, 'Concluída', 100, '2024-11-29', '2025-03-05', 3100000), (302, 'Concluída', 100, '2025-03-06', '2025-07-10', 5200000),
        (303, 'Em Andamento', 40, '2025-07-11', None, 1000000), (304, 'Em Andamento', 15, '2025-07-11', None, 1200000),
    ]
    tarefas_com_status_inicial_ids = [s[0] for s in status_inicial]
    for fk_id, status, perc, inicio_r, fim_r, custo_r in status_inicial:
        cur.execute("INSERT INTO status_tarefas (fk_tarefa_id, status, percentual_concluido, data_inicio_realizada, data_fim_realizada, custo_realizado) VALUES (?,?,?,?,?,?)", (fk_id, status, perc, inicio_r, fim_r, custo_r))
    tarefas_planejadas_ids = [t[0] for t in tarefas_baseline if t[0] not in tarefas_com_status_inicial_ids]
    for task_id in tarefas_planejadas_ids:
        cur.execute("INSERT INTO status_tarefas (fk_tarefa_id) VALUES (?)", (task_id,))

    # 5. Popula as tabelas de suporte
    recursos = [ (1, 'Eng. Civil', 'Humano', 10, 1.0), (2, 'Eng. Mecânico', 'Humano', 8, 1.1), (3, 'Equipe Terraplanagem', 'Humano', 4, 0.95), (4, 'Equipe Montagem', 'Humano', 6, 1.0) ]
    eventos_risco = [ (1, 'Greve de Transportes (BR-163)', 0.10, 'ADD_DIAS', 20, 5e5, '201,202,203'), (2, 'Período Chuvoso Excepcional', 0.25, 'MULT_DURACAO', 1.4, 1e6, '302,303,304') ]
    fluxo_caixa = [ ('2024-01', 0.5e6), ('2024-02', 1e6), ('2024-03', 1.5e6), ('2024-04', 2e6), ('2024-05', 3e6), ('2024-06', 4e6), ('2024-07', 5e6), ('2024-08', 6e6), ('2024-09', 7e6), ('2024-10', 8e6), ('2024-11', 8e6), ('2024-12', 7e6), ('2025-01', 7e6), ('2025-02', 6e6), ('2025-03', 6e6), ('2025-04', 5e6), ('2025-05', 5e6), ('2025-06', 4e6), ('2025-07', 3e6), ('2025-08', 3e6), ('2025-09', 2e6) ]
    
    cur.executemany("INSERT INTO recursos VALUES (?,?,?,?,?)", recursos)
    # (A tabela 'alocacao_recursos' pode ser populada aqui para maior realismo)
    cur.executemany("INSERT INTO eventos_risco VALUES (?,?,?,?,?,?,?)", eventos_risco)
    cur.executemany("INSERT INTO fluxo_caixa_planejado VALUES (?,?)", fluxo_caixa)
    
    conn.commit()
    print("Banco de dados populado com todos os dados finais e atualizados.")

if __name__ == '__main__':
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    DB_FILE = os.path.join(SCRIPT_DIR, 'projeto_unico.db')
    conn = sqlite3.connect(DB_FILE)
    create_database_structure(conn)
    populate_initial_data(conn)
    conn.close()
    print(f"\n---> O banco de dados '{DB_FILE}' foi criado com sucesso!")
    print("---> Agora você já pode executar 'python app.py' para iniciar o dashboard.")