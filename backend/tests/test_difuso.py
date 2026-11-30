"""Pruebas del motor difuso.

Se ejecutan con la biblioteca estándar, sin instalar nada:

    docker exec pawspace-backend python -m unittest discover -s tests -v
"""

import unittest

from src.services import difuso


class PertenenciaTest(unittest.TestCase):
    """Las funciones de pertenencia son la base de todo lo demás."""

    def test_los_extremos_pertenecen_al_conjunto(self):
        # Un trapecio que empieza en 0 tiene que dar 1 en 0, no 0: si no, los
        # casos más claros del dominio se quedan sin puntuación.
        self.assertEqual(difuso.pertenencia(0.0, (0.0, 0.0, 0.25, 0.45)), 1.0)
        self.assertEqual(difuso.pertenencia(1.0, (0.55, 0.8, 1.0, 1.0)), 1.0)

    def test_fuera_del_trapecio_vale_cero(self):
        self.assertEqual(difuso.pertenencia(0.9, (0.0, 0.0, 0.25, 0.45)), 0.0)
        self.assertEqual(difuso.pertenencia(0.1, (0.55, 0.8, 1.0, 1.0)), 0.0)

    def test_la_meseta_vale_uno(self):
        # La meseta está entre b y c, no entre a y b.
        self.assertEqual(difuso.pertenencia(0.5, (0.3, 0.5, 0.5, 0.7)), 1.0)
        self.assertEqual(difuso.pertenencia(0.15, (0.0, 0.0, 0.25, 0.45)), 1.0)

    def test_los_lados_son_lineales(self):
        # El descenso va de c a d: en 0,35 ya se ha recorrido la mitad.
        self.assertAlmostEqual(difuso.pertenencia(0.35, (0.0, 0.0, 0.25, 0.45)), 0.5, places=6)
        # Ascenso: de 0,55 a 0,80. En 0,675 se ha recorrido la mitad.
        self.assertAlmostEqual(difuso.pertenencia(0.675, (0.55, 0.8, 1.0, 1.0)), 0.5, places=6)
        # Descenso: de 0,50 a 0,70. En 0,60 también la mitad.
        self.assertAlmostEqual(difuso.pertenencia(0.60, (0.3, 0.5, 0.5, 0.7)), 0.5, places=6)

    def test_un_valor_puede_pertenecer_a_dos_conjuntos(self):
        # 0,6 está saliendo de «media» y entrando en «alta»: pertenece a las dos.
        grados = difuso.difuminar("afinidad", 0.6)

        self.assertGreater(grados["media"], 0.0)
        self.assertGreater(grados["alta"], 0.0)
        self.assertLess(grados["media"], 1.0)
        self.assertLess(grados["alta"], 1.0)


class NormalizacionTest(unittest.TestCase):
    def test_lleva_al_rango_sin_perder_distancias(self):
        self.assertEqual(difuso.normalizar([0, 5, 10]), [0.0, 0.5, 1.0])

    def test_sin_diferencias_no_inventa_orden(self):
        # Todas las candidatas con los mismos seguidores: nadie destaca.
        self.assertEqual(difuso.normalizar([3, 3, 3]), [1.0, 1.0, 1.0])

    def test_lista_vacia(self):
        self.assertEqual(difuso.normalizar([]), [])


class MotorTest(unittest.TestCase):
    """El orden de las puntuaciones es lo que importa: no el número exacto."""

    def puntuar(self, **valores):
        return difuso.relevancia(**valores)

    def test_misma_raza_activa_y_popular_encabeza(self):
        mejor = self.puntuar(afinidad=1.0, actividad=0.9, popularidad=0.8, cercania=0.0)
        peor = self.puntuar(afinidad=0.0, actividad=0.0, popularidad=0.0, cercania=0.0)

        self.assertGreater(mejor, 0.8)
        self.assertLess(peor, 0.2)

    def test_el_trato_previo_pesa_como_la_afinidad(self):
        con_trato = self.puntuar(afinidad=0.0, actividad=0.2, popularidad=0.2, cercania=1.0)
        sin_trato = self.puntuar(afinidad=0.0, actividad=0.2, popularidad=0.2, cercania=0.0)

        self.assertGreater(con_trato, sin_trato + 0.3)

    def test_lo_popular_de_otra_especie_queda_en_medio(self):
        popular_ajena = self.puntuar(afinidad=0.0, actividad=0.5, popularidad=1.0, cercania=0.0)
        misma_especie = self.puntuar(afinidad=0.7, actividad=0.9, popularidad=0.2, cercania=0.0)

        self.assertLess(popular_ajena, misma_especie)
        self.assertGreater(popular_ajena, 0.2)

    def test_la_actividad_sola_no_alcanza(self):
        # Mucha actividad de otra especie y sin trato: medio, no alto.
        activa_ajena = self.puntuar(afinidad=0.0, actividad=1.0, popularidad=0.0, cercania=0.0)

        self.assertLess(activa_ajena, 0.7)

    def test_el_sin_nada_no_es_cero_absoluto(self):
        # El centroide nunca devuelve 0: la candidata existe y puede mostrarse.
        self.assertGreater(self.puntuar(afinidad=0.0, actividad=0.0, popularidad=0.0, cercania=0.0), 0.0)

    def test_la_puntuacion_esta_acotada(self):
        for afinidad in (0.0, 0.5, 1.0):
            for actividad in (0.0, 1.0):
                for popularidad in (0.0, 1.0):
                    for cercania in (0.0, 1.0):
                        valor = self.puntuar(
                            afinidad=afinidad,
                            actividad=actividad,
                            popularidad=popularidad,
                            cercania=cercania,
                        )
                        self.assertGreaterEqual(valor, 0.0)
                        self.assertLessEqual(valor, 1.0)

    def test_es_monotona_en_la_afinidad(self):
        # Con actividad alta, la misma especie sube de media a alta; sin
        # afinidad se queda en media. La comparación se hace en ese escenario
        # porque con actividad media las dos caen en la misma regla.
        baja = self.puntuar(afinidad=0.0, actividad=1.0, popularidad=0.0, cercania=0.0)
        alta = self.puntuar(afinidad=1.0, actividad=1.0, popularidad=0.0, cercania=0.0)

        self.assertGreater(alta, baja)


class ExplicacionTest(unittest.TestCase):
    def test_devuelve_las_reglas_encendidas_con_su_fuerza(self):
        detalle = difuso.explicar(afinidad=1.0, actividad=0.9, popularidad=0.8, cercania=0.0)

        self.assertIn("relevancia", detalle)
        self.assertTrue(detalle["reglas"])
        self.assertEqual(detalle["reglas"][0]["fuerza"], 1.0)
        self.assertIn(detalle["reglas"][0]["regla"], {"misma especie y activa", "misma especie y popular"})

    def test_las_reglas_van_de_mas_a_menos_fuerza(self):
        fuerzas = [regla["fuerza"] for regla in difuso.explicar(
            afinidad=0.6, actividad=0.6, popularidad=0.6, cercania=0.6
        )["reglas"]]

        self.assertEqual(fuerzas, sorted(fuerzas, reverse=True))


if __name__ == "__main__":
    unittest.main()
