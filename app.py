"""Interfaz web local; ejecutar python app.py --demo."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
from html import escape
from datetime import date
from pathlib import Path
import argparse, sqlite3
from modelo import Academia, PLANES, Cuenta

ROOT = Path(__file__).resolve().parent
NAV = {'/':'Panel general','/deportistas':'Deportistas','/entrenadores':'Entrenadores','/planes':'Planes y precios','/asistencia':'Asistencia','/pagos':'Mensualidades y abonos','/reportes':'Reportes'}

def h(s): return escape(str(s if s is not None else ''))
def money(n): return '$'+f'{n:,}'.replace(',','.')
def input_(name,label,typ='text',value=''):
    return f'<label>{h(label)}<input required name="{name}" type="{typ}" value="{h(value)}"></label>'
def select(name,label,items):
    return f'<label>{h(label)}<select name="{name}">'+''.join(f'<option value="{h(v)}">{h(t)}</option>' for v,t in items)+'</select></label>'
def form(action,title,fields):
    return f'<section><h2>{title}</h2><form method="post"><input type="hidden" name="accion" value="{action}">{fields}<button>Guardar</button></form></section>'
def table(headers,rows):
    return '<div class="scroll"><table><thead><tr>'+''.join(f'<th>{h(x)}</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{h(x)}</td>' for x in r)+'</tr>' for r in rows)+'</tbody></table></div>'

class Web(BaseHTTPRequestHandler):
    def do_GET(self):
        u=urlparse(self.path)
        if u.path=='/estilo.css':
            data=(ROOT/'estilo.css').read_bytes(); self.send_response(200); self.send_header('Content-Type','text/css'); self.end_headers(); self.wfile.write(data); return
        if u.path not in NAV: self.send_error(404); return
        self.render(u.path,parse_qs(u.query))

    def do_POST(self):
        path=urlparse(self.path).path
        if path not in NAV: self.send_error(404); return
        try:
            size=int(self.headers.get('Content-Length','0'))
            if size>16000: raise ValueError('Solicitud demasiado grande.')
            p={k:v[0] for k,v in parse_qs(self.rfile.read(size).decode()).items()}
            a=p['accion']; db=self.server.academia
            if a=='matricula': db.matricular(p['nombre'],p['categoria'],int(p['entrenador']),p['plan'])
            elif a=='entrenador': db.entrenador(p['nombre'],p['email'])
            elif a=='plan': db.cambiar_plan(int(p['deportista']),p['plan'])
            elif a=='activo': db.activar(int(p['deportista']),p['activo']=='1')
            elif a=='asistencia': db.registrar_asistencia(int(p['deportista']),p['fecha'],p['presente']=='1')
            elif a=='emitir': db.emitir(int(p['deportista']),p['periodo'],p['vencimiento'])
            elif a=='abono': db.abonar(int(p['mensualidad']),int(p['monto']),p['fecha'],p['medio'])
            else: raise ValueError('Acción desconocida.')
        except (ValueError,KeyError,sqlite3.IntegrityError) as exc:
            self.render(path,{},str(exc),400); return
        self.send_response(303); self.send_header('Location',path+'?ok=1'); self.end_headers()

    def render(self,path,q,error='',status=200):
        db=self.server.academia; hoy=date.today().isoformat(); periodo=hoy[:7]
        ds=db.deportistas(); es=db.consultar('SELECT * FROM entrenador ORDER BY nombre'); cs=db.cuentas()
        deportistas=[(d['id'],d['nombre']) for d in ds]; entrenadores=[(e['id'],e['nombre']) for e in es]; planes=[(p,p+' · '+money(v)) for p,v in PLANES.items()]
        dsel=select('deportista','Deportista',deportistas)
        psel=select('plan','Plan',planes)
        body=''
        if path=='/':
            cards=[('Total deportistas',len(ds)),('Total entrenadores',len(es)),('Total ingresos',money(sum(c['abonado'] for c in cs))),('Total pendiente',money(sum(c['cargo']-c['abonado'] for c in cs)))]
            body='<div class="cards">'+''.join(f'<article>{label}<strong>{value}</strong></article>' for label,value in cards)+'</div><section><h2>Estado de mensualidades</h2>'+table(['Deportista','Periodo','Cargo','Abonado','Saldo'],[(c['nombre'],c['periodo'],money(c['cargo']),money(c['abonado']),money(c['cargo']-c['abonado'])) for c in cs])+'</section>'
        elif path=='/deportistas':
            body=form('matricula','Nuevo deportista',input_('nombre','Nombre')+input_('categoria','Categoría')+select('entrenador','Entrenador',entrenadores)+psel)
            body+='<section><h2>Listado de deportistas</h2><form method="get">'+select('estado','Filtrar estado',[('','Todos'),('Activo','Activo'),('Inactivo','Inactivo'),('Suspendido por mora','Suspendido por mora')])+'<button>Filtrar</button></form>'+table(['Nombre','Categoría','Entrenador','Plan','Estado','Saldo'],[(d['nombre'],d['categoria'],d['entrenador'],d['plan'],d['estado'],money(d['saldo'])) for d in ds if not q.get('estado',[''])[0] or d['estado']==q['estado'][0]])+'</section>'
            body+=form('activo','Actualizar vinculación',dsel+select('activo','Vinculación',[('1','Activo'),('0','Inactivo')]))
        elif path=='/entrenadores':
            body=form('entrenador','Nuevo entrenador',input_('nombre','Nombre')+input_('email','Correo','email'))+'<section><h2>Equipo de entrenadores</h2><div class="cards">'+''.join(f'<article><strong>{h(e["nombre"])}</strong>{h(e["email"])}</article>' for e in es)+'</div></section>'
        elif path=='/planes':
            body='<div class="cards">'+''.join(f'<article>{h(p)}<strong>{money(v)}</strong>Mensualidad COP</article>' for p,v in PLANES.items())+'</div>'+form('plan','Cambiar plan (próximos cobros)',dsel+psel)
            body+='<section><h2>Historial de planes</h2>'+table(['Deportista','Plan','Fecha'],[(r['nombre'],r['plan'],r['fecha']) for r in db.consultar('SELECT d.nombre,p.plan,p.fecha FROM plan_historial p JOIN deportista d ON d.id=p.deportista_id ORDER BY p.id DESC')])+'</section>'
        elif path=='/asistencia':
            body=form('asistencia','Registrar o actualizar asistencia',dsel+input_('fecha','Fecha','date',hoy)+select('presente','Asistencia',[('1','Presente'),('0','Ausente')]))
            body+='<section><h2>Historial de asistencia</h2>'+table(['Deportista','Fecha','Asistencia'],[(r['nombre'],r['fecha'],'Presente' if r['presente'] else 'Ausente') for r in db.consultar('SELECT d.nombre,a.fecha,a.presente FROM asistencia a JOIN deportista d ON d.id=a.deportista_id ORDER BY a.fecha DESC')])+'</section>'
        elif path=='/pagos':
            body=form('emitir','Generar mensualidad',dsel+input_('periodo','Periodo','month',periodo)+input_('vencimiento','Vencimiento','date',hoy))
            body+=form('abono','Registrar abono verificado',select('mensualidad','Mensualidad',[(c['id'],c['nombre']+' · '+c['periodo']+' · '+money(c['cargo']-c['abonado'])) for c in cs if c['cargo']>c['abonado']])+input_('monto','Monto COP','number')+input_('fecha','Fecha','date',hoy)+select('medio','Medio',[(m,m) for m in ('Efectivo','Transferencia')]))
            body+='<section><h2>Estado de cuenta</h2>'+table(['Deportista','Periodo','Plan','Vence','Cargo','Abonado','Saldo'],[(c['nombre'],c['periodo'],c['plan'],c['vencimiento'],money(c['cargo']),money(c['abonado']),money(c['cargo']-c['abonado'])) for c in cs])+'</section><section><h2>Historial de abonos</h2>'+table(['Deportista','Periodo','Fecha','Monto','Medio'],[(r['nombre'],r['periodo'],r['fecha'],money(r['monto']),r['medio']) for r in db.consultar('SELECT d.nombre,m.periodo,p.fecha,p.monto,p.medio FROM pago p JOIN mensualidad m ON m.id=p.mensualidad_id JOIN deportista d ON d.id=m.deportista_id ORDER BY p.id DESC')])+'</section>'
        elif path=='/reportes':
            periodo=q.get('periodo',[periodo])[0]; rows=db.reporte(periodo)
            body='<section><h2>Asistencia y finanzas por periodo</h2><form method="get">'+input_('periodo','Periodo','month',periodo)+'<button>Consultar</button></form>'+table(['Deportista','Periodo','Cargo','Abonado','Saldo','Asistencias'],[(r['nombre'],r['periodo'],money(r['cargo']),money(r['abonado']),money(r['cargo']-r['abonado']),r['asistencias']) for r in rows])+'</section><section><h2>Morosidad actual</h2>'+table(['Deportista','Estado','Saldo total'],[(d['nombre'],d['estado'],money(d['saldo'])) for d in ds if d['estado']=='Suspendido por mora'])+'</section>'
        nav=''.join(f'<a class="{"selected" if path==url else ""}" href="{url}">{label}</a>' for url,label in NAV.items())
        msg=f'<p class="error">{h(error)}</p>' if error else ('<p class="success">Registro guardado correctamente.</p>' if q.get('ok') else '')
        data=f'<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SoftChess | {NAV[path]}</title><link rel="stylesheet" href="/estilo.css"><body><aside><a class="brand" href="/">SoftChess</a><nav>{nav}</nav></aside><main><header>ACADEMIA DE AJEDREZ <span>Entorno de demostración</span></header><h1>{NAV[path]}</h1>{msg}{body}</main></body></html>'.encode()
        self.send_response(status); self.send_header('Content-Type','text/html; charset=utf-8'); self.end_headers(); self.wfile.write(data)

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--demo',action='store_true'); parser.add_argument('--db',default=str(ROOT/'softchess.db')); parser.add_argument('--port',type=int,default=8000); args=parser.parse_args()
    server=HTTPServer(('127.0.0.1',args.port),Web); server.academia=Academia(args.db)
    if args.demo: server.academia.sembrar()
    print(f'SoftChess: http://127.0.0.1:{args.port}',flush=True); server.serve_forever()
