import dash
from dash import Dash, html, dcc
import dash_bootstrap_components as dbc

app = Dash(__name__, use_pages=True, suppress_callback_exceptions=True, 
           external_stylesheets=[dbc.themes.SLATE, 'assets/style.css'])
server = app.server

app.layout = html.Div([
    # Componente Location global para toda a aplicação
    dcc.Location(id='url', refresh=False),
    
    html.Div(className='header', children=[
        html.H1("⛏️ PMO Control Tower - Projeto Mina de Ferro"),
    ]),
    html.Div(className='main-container', children=[
        html.Div(className='sidebar', children=[
            html.H3("Navegação"),
            html.Hr(),
            dbc.Nav(
                [dcc.Link(f"{page['name']}", href=page["relative_path"], className="nav-link") 
                 for page in dash.page_registry.values()],
                vertical=True,
                pills=True,
            )
        ]),
        html.Div(className='content', children=[
            dash.page_container
        ])
    ])
])

if __name__ == '__main__':
    app.run(debug=True)