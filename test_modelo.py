import tempfile, unittest, sqlite3
from pathlib import Path
from datetime import date
from modelo import Academia

class Pruebas(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.archivo=Path(self.tmp.name)/'test.db'; self.db=Academia(self.archivo)
        e=self.db.entrenador('Entrenador','demo@example.test')
        self.d=self.db.matricular('Deportista','Sub 12',e,'Básico',date(2026,12,1))
        self.m=self.db.emitir(self.d,'2026-12','2026-12-05')
    def test_01_matricula(self):
        self.assertEqual(self.db.deportistas()[0]['plan'],'Básico')
    def test_02_abono_y_mora(self):
        self.db.abonar(self.m,30000,'2026-12-06','Efectivo')
        d=self.db.deportistas(date(2026,12,7))[0]
        self.assertEqual((d['saldo'],d['estado']),(50000,'Suspendido por mora'))
    def test_03_pago_total(self):
        self.db.abonar(self.m,80000,'2026-12-07','Transferencia')
        self.assertEqual(self.db.deportistas(date(2026,12,8))[0]['estado'],'Activo')
    def test_04_exceso(self):
        with self.assertRaises(ValueError): self.db.abonar(self.m,80001,'2026-12-07','Efectivo')
        self.assertEqual(self.db.cuentas()[0]['abonado'],0)
    def test_05_cambio_plan(self):
        self.db.cambiar_plan(self.d,'Premium',date(2026,12,8))
        self.db.emitir(self.d,'2027-01','2027-01-05')
        self.assertEqual([c['cargo'] for c in self.db.cuentas()],[160000,80000])
    def test_06_asistencia_reporte(self):
        self.db.registrar_asistencia(self.d,'2026-12-06',True)
        self.db.registrar_asistencia(self.d,'2026-12-06',False)
        self.db.registrar_asistencia(self.d,'2026-12-07',True)
        self.assertEqual(self.db.reporte('2026-12')[0]['asistencias'],1)
    def test_07_duplicado(self):
        with self.assertRaises(sqlite3.IntegrityError): self.db.emitir(self.d,'2026-12','2026-12-05')
    def test_08_inactivo(self):
        self.db.activar(self.d,False)
        self.assertEqual(self.db.deportistas()[0]['estado'],'Inactivo')
    def test_09_persistencia(self):
        self.db.abonar(self.m,20000,'2026-12-07','Efectivo')
        self.assertEqual(Academia(self.archivo).cuentas()[0]['abonado'],20000)
if __name__=='__main__': unittest.main()
