"""Dominio y persistencia del prototipo SoftChess."""
import sqlite3
from datetime import date
from dataclasses import dataclass
from contextlib import contextmanager

PLANES = {'Básico': 80000, 'Standard': 120000, 'Premium': 160000}

@dataclass(frozen=True)
class Cuenta:
    cargo: int
    abonado: int
    vencimiento: date
    activo: bool

    @property
    def saldo(self):
        return max(0, self.cargo - self.abonado)

    def estado(self, hoy):
        if not self.activo:
            return 'Inactivo'
        return 'Suspendido por mora' if self.saldo and hoy > self.vencimiento else 'Activo'

class Academia:
    def __init__(self, archivo):
        self.archivo = archivo
        with self.conexion() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS entrenador(id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, email TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS deportista(id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, categoria TEXT NOT NULL, entrenador_id INTEGER REFERENCES entrenador(id), activo INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS plan_historial(id INTEGER PRIMARY KEY, deportista_id INTEGER NOT NULL REFERENCES deportista(id), plan TEXT NOT NULL, fecha TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS mensualidad(id INTEGER PRIMARY KEY, deportista_id INTEGER NOT NULL REFERENCES deportista(id), periodo TEXT NOT NULL, plan TEXT NOT NULL, cargo INTEGER NOT NULL CHECK(cargo>0), vencimiento TEXT NOT NULL, UNIQUE(deportista_id,periodo));
            CREATE TABLE IF NOT EXISTS pago(id INTEGER PRIMARY KEY, mensualidad_id INTEGER NOT NULL REFERENCES mensualidad(id), monto INTEGER NOT NULL CHECK(monto>0), fecha TEXT NOT NULL, medio TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS asistencia(id INTEGER PRIMARY KEY, deportista_id INTEGER NOT NULL REFERENCES deportista(id), fecha TEXT NOT NULL, presente INTEGER NOT NULL CHECK(presente IN (0,1)), UNIQUE(deportista_id,fecha));
            ''')

    @contextmanager
    def conexion(self):
        db = sqlite3.connect(self.archivo)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()

    def consultar(self, sql, args=()):
        with self.conexion() as db:
            return [dict(r) for r in db.execute(sql, args)]

    def entrenador(self, nombre, email):
        if not nombre.strip() or '@' not in email:
            raise ValueError('Nombre y correo válidos son obligatorios.')
        with self.conexion() as db:
            return db.execute('INSERT INTO entrenador(nombre,email) VALUES (?,?)', (nombre.strip(),email.strip())).lastrowid

    def matricular(self, nombre, categoria, entrenador, plan, hoy=None):
        hoy = hoy or date.today()
        if not nombre.strip() or not categoria.strip() or plan not in PLANES:
            raise ValueError('Complete nombre, categoría y plan válido.')
        with self.conexion() as db:
            ident = db.execute('INSERT INTO deportista(nombre,categoria,entrenador_id) VALUES (?,?,?)',(nombre.strip(),categoria.strip(),entrenador)).lastrowid
            db.execute('INSERT INTO plan_historial(deportista_id,plan,fecha) VALUES (?,?,?)',(ident,plan,hoy.isoformat()))
            return ident

    def cambiar_plan(self, ident, plan, hoy=None):
        if plan not in PLANES:
            raise ValueError('Plan inválido.')
        with self.conexion() as db:
            db.execute('INSERT INTO plan_historial(deportista_id,plan,fecha) VALUES (?,?,?)',(ident,plan,(hoy or date.today()).isoformat()))

    def activar(self, ident, activo):
        with self.conexion() as db:
            db.execute('UPDATE deportista SET activo=? WHERE id=?',(int(activo),ident))

    def emitir(self, ident, periodo, vencimiento):
        fecha = date.fromisoformat(vencimiento)
        if fecha.strftime('%Y-%m') != periodo:
            raise ValueError('El vencimiento debe pertenecer al periodo.')
        with self.conexion() as db:
            row = db.execute('SELECT plan FROM plan_historial WHERE deportista_id=? ORDER BY id DESC LIMIT 1',(ident,)).fetchone()
            if not row:
                raise ValueError('Deportista sin plan.')
            plan = row['plan']
            return db.execute('INSERT INTO mensualidad(deportista_id,periodo,plan,cargo,vencimiento) VALUES (?,?,?,?,?)',(ident,periodo,plan,PLANES[plan],vencimiento)).lastrowid

    def abonar(self, mensualidad, monto, fecha, medio):
        date.fromisoformat(fecha)
        if monto <= 0 or medio not in ('Efectivo','Transferencia'):
            raise ValueError('Monto positivo y medio válido requeridos.')
        with self.conexion() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('''SELECT m.cargo-COALESCE(SUM(p.monto),0) saldo FROM mensualidad m LEFT JOIN pago p ON p.mensualidad_id=m.id WHERE m.id=? GROUP BY m.id''',(mensualidad,)).fetchone()
            if not row or monto > row['saldo']:
                raise ValueError('El abono supera el saldo o la mensualidad no existe.')
            db.execute('INSERT INTO pago(mensualidad_id,monto,fecha,medio) VALUES (?,?,?,?)',(mensualidad,monto,fecha,medio))

    def registrar_asistencia(self, ident, fecha, presente):
        date.fromisoformat(fecha)
        with self.conexion() as db:
            db.execute('''INSERT INTO asistencia(deportista_id,fecha,presente) VALUES (?,?,?) ON CONFLICT(deportista_id,fecha) DO UPDATE SET presente=excluded.presente''',(ident,fecha,int(presente)))

    def cuentas(self):
        return self.consultar('''SELECT m.*,d.nombre,d.activo,COALESCE(SUM(p.monto),0) abonado FROM mensualidad m JOIN deportista d ON d.id=m.deportista_id LEFT JOIN pago p ON p.mensualidad_id=m.id GROUP BY m.id ORDER BY m.periodo DESC,m.id''')

    def deportistas(self, hoy=None):
        hoy = hoy or date.today()
        personas = self.consultar('''SELECT d.*, e.nombre entrenador,(SELECT plan FROM plan_historial WHERE deportista_id=d.id ORDER BY id DESC LIMIT 1) plan FROM deportista d LEFT JOIN entrenador e ON e.id=d.entrenador_id ORDER BY d.nombre''')
        cuentas = self.cuentas()
        for d in personas:
            propias = [c for c in cuentas if c['deportista_id']==d['id']]
            d['saldo'] = sum(c['cargo']-c['abonado'] for c in propias)
            d['estado'] = 'Inactivo' if not d['activo'] else ('Suspendido por mora' if any(Cuenta(c['cargo'],c['abonado'],date.fromisoformat(c['vencimiento']),True).estado(hoy)=='Suspendido por mora' for c in propias) else 'Activo')
        return personas

    def reporte(self, periodo):
        return self.consultar('''SELECT d.nombre,m.periodo,m.cargo,COALESCE((SELECT SUM(monto) FROM pago WHERE mensualidad_id=m.id),0) abonado,(SELECT COUNT(*) FROM asistencia a WHERE a.deportista_id=d.id AND substr(a.fecha,1,7)=m.periodo AND a.presente=1) asistencias FROM mensualidad m JOIN deportista d ON d.id=m.deportista_id WHERE m.periodo=? ORDER BY d.nombre''',(periodo,))

    def sembrar(self):
        if self.consultar('SELECT id FROM entrenador LIMIT 1'):
            return
        e = self.entrenador('Laura Gómez (demo)','laura@example.test')
        self.entrenador('Carlos Ruiz (demo)','carlos@example.test')
        hoy = date.today()
        for nombre,cat,plan,monto in [('Ana Pérez','Sub 10','Básico',80000),('Luis Torres','Sub 14','Standard',50000),('Sofía Díaz','Sub 12','Premium',0)]:
            ident = self.matricular(nombre+' (demo)',cat,e,plan)
            m = self.emitir(ident,hoy.strftime('%Y-%m'),hoy.replace(day=5).isoformat())
            if monto:
                self.abonar(m,monto,hoy.isoformat(),'Transferencia')
            self.registrar_asistencia(ident,hoy.isoformat(),True)
