"""Prueba HTTP real y capturas del HTML devuelto; usa Playwright opcional."""
from urllib.request import build_opener, ProxyHandler, Request
from urllib.parse import urlencode
from pathlib import Path
from datetime import date
import os, re
from playwright.sync_api import sync_playwright
base=os.getenv('SOFTCHESS_URL','http://127.0.0.1:8000')
out=Path(__file__).parent/'evidencias'; out.mkdir(exist_ok=True)
opener=build_opener(ProxyHandler({}))
def get(path, data=None):
    req=Request(base+path,data=urlencode(data).encode() if data else None)
    with opener.open(req) as response:
        assert response.status==200
        return response.read().decode()
def submit(path, **fields):
    html=get(path,fields)
    assert 'Registro guardado correctamente.' in html
    return html
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1280,'height':900})
    css=get('/estilo.css')
    def capture(html,name):
        # Render del HTML real con su CSS real; no se navega directamente por restricciones del entorno.
        page.set_content(html.replace('<link rel="stylesheet" href="/estilo.css">','<style>'+css+'</style>'))
        page.screenshot(path=str(out/(name+'.png')),full_page=True)
    for path,name in [('/','panel'),('/deportistas','deportistas'),('/entrenadores','entrenadores'),('/planes','planes'),('/asistencia','asistencia'),('/pagos','pagos'),('/reportes','reportes')]:
        html=get(path); capture(html,name); print('OK GET',path)
    nombre='Prueba HTTP '+date.today().isoformat()
    html=submit('/deportistas',accion='matricula',nombre=nombre,categoria='Sub 16',entrenador='1',plan='Básico')
    ident=re.search(r'<option value="(\d+)">'+nombre+r'</option>',html).group(1)
    print('OK matrícula HTTP y listado')
    hoy=date.today().isoformat()
    html=submit('/pagos',accion='emitir',deportista=ident,periodo=hoy[:7],vencimiento=hoy)
    mensualidad=re.search(r'<option value="(\d+)">'+nombre+r' ·',html).group(1)
    submit('/pagos',accion='abono',mensualidad=mensualidad,monto='30000',fecha=hoy,medio='Efectivo')
    print('OK emisión y abono HTTP')
    submit('/asistencia',accion='asistencia',deportista=ident,fecha=hoy,presente='1')
    html=get('/reportes'); capture(html,'flujo_validado')
    row=page.get_by_role('row').filter(has_text=nombre).first
    assert '$50.000' in row.inner_text() and row.locator('td').last.inner_text()=='1'
    print('OK asistencia y reporte integrado: saldo 50.000, una asistencia')
    page.set_viewport_size({'width':390,'height':844}); capture(get('/asistencia'),'movil')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    print('OK render asistencia móvil 390 px, sin desbordamiento global')
    browser.close()
