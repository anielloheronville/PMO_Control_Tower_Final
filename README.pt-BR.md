# PMO Control Tower: Projeto de Implantação de Mina

[English](README.md) | **Português**

Aplicação Dash multipágina que acompanha um projeto de capital, a implantação de uma mina de minério de ferro, por meio de Gerenciamento de Valor Agregado (EVM), um simulador de cronograma que respeita dependências, análise de risco por Monte Carlo, um gráfico de Gantt linha de base vs. realizado e uma visão de desempenho por gerente.

## Visão geral

O escritório de gerenciamento de projetos (PMO) de um grande projeto de capital precisa responder às mesmas perguntas o tempo todo. Estamos dentro do orçamento? Estamos no prazo? Que data de término e que custo final são realistas quando se consideram os riscos conhecidos? Qual gerente responde por cada desvio?

A aplicação responde a essas perguntas a partir de um único banco SQLite. O banco é populado com um projeto fictício: 16 tarefas de linha de base em 7 fases (engenharia, licenciamento, suprimentos, infraestrutura, construção civil, montagem e comissionamento), 10 gerentes, um fluxo de caixa mensal planejado, 4 grupos de recursos e 2 eventos de risco. A data de status de referência é **17/09/2025**.

O público-alvo são analistas de PMO, diretores de projeto e gerentes funcionais. A interface está em português do Brasil e os valores aparecem em reais (R$).

## Principais funcionalidades

| Página (rota) | O que faz |
|---|---|
| **Painel de Controle (KPIs)** `/` | Cards de KPI (projeto, diretora, data do relatório, status, % concluído medido como EV / orçamento). Mostra um gráfico de rosca com o status das tarefas e um placar da equipe com o progresso por EV, o custo planejado e o custo real de cada gerente. |
| **Gestão Financeira (EVM)** `/financeiro` | Escolha uma data de status para obter CPI, SPI, EV, AC e PV. Mostra a curva S de custo (fluxo de caixa planejado acumulado vs. custo real acumulado) e a divisão do orçamento entre CAPEX e OPEX. |
| **Simulador de Recursos** `/simulador-recursos` | Avança o projeto até a data escolhida. Uma tarefa inicia quando sua data planejada de início já passou, suas predecessoras estão concluídas e a capacidade disponível atende à necessidade de recursos. A duração é ajustada pelo fator de produtividade dos recursos humanos alocados. Os novos status são gravados de volta no banco. Mostra o log da simulação, a contagem de tarefas aguardando dependências ou recursos, um gráfico de utilização de recursos e a tabela de tarefas em espera. |
| **Análise de Risco (Monte Carlo)** `/simulador-risco` | Recebe uma data de início e um número de iterações (padrão de 5.000). Cada iteração amostra durações e custos de distribuições triangulares (otimista / mais provável / pessimista), dispara eventos de risco conforme sua probabilidade e encadeia as tarefas no modelo término-início. Apresenta data e custo P50/P90, histogramas de ambos e a frequência com que cada risco ocorreu. |
| **Cronograma Detalhado (Gantt)** `/gantt` | Barras de linha de base e de realizado para cada tarefa. As dicas de contexto mostram o desvio de início e de término em dias (atraso / adiantamento / no prazo). |
| **Desempenho por Gerente** `/desempenho-gerentes` | Selecione um gerente no placar para ver medidores de CPI e SPI (vermelho < 0,95; âmbar 0,95–1,05; verde > 1,05) e a lista de tarefas desse gerente. |

### Motores de cálculo (`engines.py`)

- **EVM.** O PV é a soma do desembolso mensal planejado até o mês de status. EV = Σ(% concluído × custo mais provável). AC = Σ custo real. CPI = EV / AC e SPI = EV / PV.
- **Simulação de recursos.** Um agendador iterativo que verifica dependências e capacidade de recursos e depois grava no SQLite o status, o início real e o término real de cada tarefa.
- **Monte Carlo.** Amostragem triangular com eventos de risco probabilísticos e agendamento término-início. Retorna a distribuição das datas de conclusão e dos custos totais.
- **Preditor de conclusão.** `train_and_predict_completion` ajusta uma regressão linear do scikit-learn que explica o atraso no término pela duração e pelo custo das tarefas concluídas. Está implementado, mas ainda não é usado em nenhuma página.

## Stack tecnológica

- **Python** com **Dash 3** no modo multipágina (`use_pages=True`)
- **Dash Bootstrap Components** (tema Slate), **Dash Iconify** e CSS próprio em `assets/style.css`
- **Plotly** (Express e Graph Objects): gráficos de rosca, curva S, histogramas, linha do tempo e medidores
- **pandas**, **NumPy** e **scikit-learn**
- **SQLite** por meio do módulo `sqlite3` da biblioteca padrão

## Modelo de dados

| Tabela | Conteúdo |
|---|---|
| `gerentes` | Equipe de gestão: nome, área/função |
| `portfolio` | Cabeçalho do projeto: nome, código, diretora, orçamento aprovado, status geral |
| `tarefas` | Linha de base aprovada: fase, tarefa, tipo de custo (CAPEX/OPEX), datas planejadas, estimativas de três pontos de duração e custo, predecessoras (IDs separados por vírgula), prioridade, indicador de caminho crítico, gerente responsável |
| `status_tarefas` | Progresso de cada tarefa: status, % concluído, início/término reais, custo real |
| `recursos` | Grupos de recursos: tipo, quantidade disponível, fator de produtividade |
| `alocacao_recursos` | Recursos exigidos por cada tarefa (vazia nos dados iniciais) |
| `eventos_risco` | Eventos de risco: probabilidade, tipo de impacto, valor do impacto, custo adicional, tarefas afetadas |
| `fluxo_caixa_planejado` | Desembolso planejado por mês |

## Estrutura do projeto

```
app.py                 # Ponto de entrada do Dash: cabeçalho, navegação lateral, contêiner de páginas
engines.py             # Simulação de recursos, EVM, Monte Carlo e preditor de ML
setup_database.py      # Cria o esquema e popula o projeto_unico.db
projeto_unico.db       # Banco SQLite com o projeto de exemplo
assets/style.css       # Estilo do tema escuro
pages/                 # Um módulo por página (01_visao_geral.py ... 06_desempenho_gerentes.py)
requirements.txt
```

## Como executar

Requisitos: Python 3.10 ou mais recente. O desenvolvimento usou o CPython 3.13, e a versão fixada do NumPy exige no mínimo o 3.10.

```bash
git clone https://github.com/anielloheronville/PMO_Control_Tower_Final.git
cd PMO_Control_Tower_Final
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python setup_database.py           # opcional: recria o projeto_unico.db a partir dos dados iniciais
python app.py                      # http://127.0.0.1:8050
```

O `requirements.txt` é uma exportação completa do ambiente, com cerca de 280 pacotes, entre eles TensorFlow e PyTorch. O código da aplicação importa só alguns deles, então uma instalação mais enxuta também funciona:

```bash
pip install dash dash-bootstrap-components dash-iconify plotly pandas numpy scikit-learn
```

- Não é preciso configurar variáveis de ambiente.
- Para implantação via WSGI, o servidor Flask fica exposto como `app.server`. Por exemplo, `gunicorn app:server` funciona em Linux/macOS.

## Dados

Todos os dados são **fictícios** e definidos em `setup_database.py`:

- um projeto de implantação de mina com orçamento aprovado de R$ 150 milhões
- uma linha de base de janeiro de 2024 a julho de 2026
- um retrato do progresso em 17/09/2025

Os nomes dos gerentes são fictícios. O Simulador de Recursos grava seus resultados no `projeto_unico.db`, então o banco versionado pode se distanciar dos dados iniciais depois de algumas simulações. Execute `python setup_database.py` para restaurá-lo.

## Limitações e próximos passos

- **As restrições de recursos não entram em ação.** Os dados iniciais deixam `alocacao_recursos` vazia, então a verificação de capacidade nunca bloqueia uma tarefa e o gráfico de utilização mostra uso zero. Incluir alocações permitiria demonstrar a lógica de recursos.
- **Tarefas em andamento nunca terminam no simulador.** As tarefas cadastradas como "em andamento" não têm data real de término, por isso nunca são concluídas, e o % concluído não avança com o tempo.
- **Escopo do Monte Carlo.** Só os impactos de risco do tipo `ADD_DIAS` (adicionar dias) alteram durações. O tipo `MULT_DURACAO` soma seu custo, mas não aumenta durações. As tarefas são agendadas apenas pelos vínculos término-início a partir da data de início escolhida, que por padrão é 15/01/2025, enquanto a linha de base começa em 15/01/2024.
- **O EVM por gerente difere da página de EVM.** A página de Desempenho por Gerente rateia o PV pela participação de cada gerente em um orçamento fixo no código de R$ 150 milhões e usa a data atual do servidor, e não uma data de status escolhida pelo usuário.
- **Valores fixos no código.** A data do relatório (17/09/2025) e o card de status "Em Execução" estão fixos no código.
- **Preditor sem uso.** O preditor de conclusão por ML não aparece na interface.
- **Lacunas de engenharia.** Não há testes automatizados nem autenticação. O `requirements.txt` deveria ser reduzido às dependências diretas, e há arquivos `__pycache__` compilados no repositório.

## Autor

[anielloheronville](https://github.com/anielloheronville) no GitHub
