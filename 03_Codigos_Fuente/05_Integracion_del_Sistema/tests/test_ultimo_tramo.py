"""Último tramo medido (``grip.final_push_ms``) y «insistir hasta agarrar».

Evidencia: *probado con dobles sintéticos* (``SceneWorld`` de las pruebas del
comportamiento, ampliado aquí con una garra que «traga» la pieza). La tabla de
pulsos real solo se LEE. Nada de esto es evidencia física: el último tramo y el
modo persistente siguen PENDIENTES DE PRUEBA FÍSICA.
"""

from dataclasses import replace
import json
from pathlib import Path
import time
import unittest

from ai.comportamiento import BehaviorMachine, BehaviorState, validate_config
from app import autonomy_config
from app.contracts import (
    ActionKind,
    ActuationOutcome,
    BehaviorStage as S,
    Percept,
    ServoIntent,
    TargetEstimate,
    TrackShape,
)
from control.arm_sequence import ArmSequencer, ArmSettings
from tests.test_m24b_comportamiento import (
    CLOSES,
    MODEL,
    TABLE,
    Driver,
    SceneWorld,
    config,
    cube,
    ident,
)

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "fixtures" / "ultimo_tramo_secuencias_base.json"
PUSH_MS = 120
DRIVES = (ActionKind.MOVE, ActionKind.PULSE)
ACTS = DRIVES + (ActionKind.SERVO, ActionKind.ENABLE_SERVO)


def push_config(push=PUSH_MS, **behavior):
    """Configuración de las pruebas con el último tramo (``grip.final_push_ms``)."""
    c = config(markers=False, **behavior)
    c["grip"]["final_push_ms"] = push
    return autonomy_config.validate(c)


def persistent_config(push=PUSH_MS, **extra):
    behavior = dict(solo_agarre=True, agarre_persistente=True)
    behavior.update(extra)
    return push_config(push, **behavior)


class PushWorld(SceneWorld):
    """Doble de la escena con el último tramo.

    * El empuje de ``push_ms`` con la garra abierta y la pieza en el punto de empuje
      la mete en la garra: la cámara la ve cortada y más grande (``inside_size``) o
      no la ve (``hide_inside``).
    * ``fail_closes``: los primeros N cierres no la sujetan (la pieza se queda).
    * ``no_effect_pushes``: los primeros N empujes la alejan (rueda que patina y
      golpe a la pieza): queda completa, lejos y alineada.
    * ``vanish_after_back``: tras el primer retroceso de reintento la pieza
      desaparece de la escena (alguien la retiró).
    """

    def __init__(self, pieces, push_ms=PUSH_MS, fail_closes=0, no_effect_pushes=0,
                 hide_inside=False, inside_size=0.6, vanish_after_back=False):
        super().__init__(pieces, stations=(), grab="siempre")
        self.push_ms = push_ms
        self.fail_closes = fail_closes
        self.no_effect_pushes = no_effect_pushes
        self.hide_inside = hide_inside
        self.inside_size = inside_size
        self.vanish_after_back = vanish_after_back
        self.closes = 0
        self.pushes = 0
        self.drives = []

    def view(self, idn):
        targets, markers = super().view(idn)
        if self.hide_inside:
            inside = {pc["id"] + 100 * self.epoch for pc in self.pieces if pc.get("inside")}
            targets = [t for t in targets if t.track_id not in inside]
        return targets, markers

    def drive(self, pattern, ms):
        self.drives.append((pattern, ms))
        if pattern == "adelante" and ms == self.push_ms:
            self.pushes += 1
            for pc in self._visible():
                if pc["size"] >= 0.28 and abs(self._ex(pc["bearing"])) <= 0.2 \
                        and self.gripper >= 60:
                    if self.pushes <= self.no_effect_pushes:
                        pc["size"] = 0.20
                    else:
                        pc["size"] = self.inside_size
                        pc["inside"] = True
                        self.epoch += 1  # la oclusión cambia el track_id
            return
        super().drive(pattern, ms)
        if pattern == "atras":
            for pc in self.pieces:
                if pc is not self.held:  # la pieza sujeta sigue dentro (y tapada)
                    pc.pop("inside", None)
            if self.vanish_after_back and ms == 150:
                self.pieces = [pc for pc in self.pieces if pc is self.held]

    def servo(self, name, degrees):
        if name == "garra" and degrees < self.gripper:
            self.closes += 1
            if self.closes <= self.fail_closes:
                self.gripper = degrees  # cierra sin sujetar
                return
        super().servo(name, degrees)


class FrameDriver(Driver):
    """Registra, para cada orden de movimiento, los cuadros nuevos en reposo que la
    máquina había visto desde la actuación anterior (``state.frames``)."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.drive_frames = []

    def step(self, dt=0.1):
        d = super().step(dt)
        if d.kind in DRIVES:
            self.drive_frames.append(self.machine.state.frames)
        return d


def is_push(d):
    return d.kind is ActionKind.PULSE and d.stage is S.RECOGER and d.motion.pattern == "adelante"


def actuations(drv):
    return [d for d, _ in drv.log if d.kind not in (ActionKind.WAIT, ActionKind.DONE,
                                                    ActionKind.ABORT)]


def closes(drv):
    """Órdenes de cierre sobre la pieza (no la confirmación «mantener cerrada»)."""
    return [d for d in drv.decisions(ActionKind.SERVO)
            if d.servo.name == "garra" and d.servo.degrees < 60 and "SUJETA" not in d.reason]


def sequence(drv):
    """Etapas y órdenes de un ciclo (sin textos): base de la prueba de no regresión."""
    out = []
    for d, _ in drv.log:
        if d.kind is ActionKind.WAIT:
            continue
        item = [d.stage.value, d.kind.value]
        if d.kind is ActionKind.PULSE:
            item += [d.motion.pattern, d.motion.ms]
        elif d.kind is ActionKind.MOVE:
            item += [d.profile, d.caps.max_ms]
        elif d.servo is not None:
            item += [d.servo.name, d.servo.degrees]
        out.append(item)
    return out


def scenarios():
    """Ciclos simulados con ``final_push_ms = null`` (los mismos que la base)."""
    runs = {}
    drv = Driver(SceneWorld([cube(bearing=8.0, size=0.18)], stations=()),
                 cfg=config(markers=False, solo_agarre=True), arm=True)
    drv.run()
    runs["solo_agarre_exito"] = (sequence(drv), drv.machine.result)
    drv = Driver(SceneWorld([cube(bearing=8.0, size=0.18)], stations=(), grab="nunca"),
                 cfg=config(markers=False, solo_agarre=True), arm=True)
    drv.run()
    runs["solo_agarre_descarte"] = (sequence(drv), drv.machine.result)
    drv = Driver(SceneWorld([cube(bearing=8.0, size=0.18)], stations=((0, 20.0, 0.12),)),
                 cfg=config(), arm=True)
    drv.run()
    runs["ciclo_completo"] = (sequence(drv), drv.machine.result)
    drv = Driver(SceneWorld([cube(bearing=0.0, size=0.18)], stations=(), grab="cerca"),
                 cfg=config(markers=False, solo_agarre=True))
    drv.run()
    runs["solo_agarre_cerca"] = (sequence(drv), drv.machine.result)
    return {k: {"secuencia": s, "resultado": r} for k, (s, r) in runs.items()}


# ---------------------------------------------------------------------------
# 1. No regresión con final_push_ms = null
# ---------------------------------------------------------------------------


class NoRegresionTest(unittest.TestCase):
    def test_null_push_keeps_the_same_stages_and_orders(self):
        self.assertIsNone(autonomy_config.defaults()["grip"]["final_push_ms"])
        golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
        current = scenarios()
        self.assertEqual(sorted(golden), sorted(current))
        for name in golden:
            with self.subTest(escenario=name):
                self.assertEqual(current[name]["resultado"], golden[name]["resultado"])
                self.assertEqual(current[name]["secuencia"], golden[name]["secuencia"])

    def test_old_files_without_final_push_still_load(self):
        c = autonomy_config.defaults()
        del c["grip"]["final_push_ms"]
        self.assertIsNone(autonomy_config.validate(c)["grip"]["final_push_ms"])
        self.assertNotIn("final_push_ms", c["grip"])  # validate no muta la entrada


# ---------------------------------------------------------------------------
# 2-3. Empuje, cierre y empuje sin efecto
# ---------------------------------------------------------------------------


class EmpujeTest(unittest.TestCase):
    def test_one_push_of_final_push_ms_then_close_without_piece_in_roi(self):
        w = PushWorld([cube(bearing=0.0, size=0.18)], hide_inside=True)
        drv = Driver(w, cfg=push_config(solo_agarre=True), arm=True)
        drv.run()
        pushes = [d for d in drv.decisions(ActionKind.PULSE) if is_push(d)]
        self.assertEqual(len(pushes), 1)
        self.assertEqual(pushes[0].motion.ms, PUSH_MS)
        self.assertEqual(pushes[0].caps.allowed_patterns, ("adelante",))  # recto
        self.assertIn("último tramo medido", pushes[0].reason)
        acts = actuations(drv)
        after = acts[acts.index(pushes[0]) + 1]
        # La orden siguiente es cerrar, aunque la pieza ya no se vea (tapada).
        self.assertEqual((after.kind, after.servo.name, after.servo.degrees),
                         (ActionKind.SERVO, "garra", 45))
        self.assertIn("último tramo", after.reason)
        self.assertEqual(drv.machine.result, "agarre_completado")
        # Base en agarre (75°) cuando se ordenó el empuje.
        base_at_push = [b for d, b in drv.log if is_push(d)]
        self.assertEqual(base_at_push, [75])

    def test_push_without_effect_does_not_close_and_returns_to_approach(self):
        w = PushWorld([cube(bearing=0.0, size=0.18)], no_effect_pushes=1)
        drv = Driver(w, cfg=push_config(solo_agarre=True))
        first = drv.run(stop=is_push)
        self.assertEqual(first.motion.ms, PUSH_MS)
        for _ in range(4):
            d = drv.step()
            if d.kind is not ActionKind.WAIT:
                break
        self.assertFalse(closes(drv))  # no cerró
        self.assertIs(drv.machine.stage, S.APROXIMAR)
        self.assertEqual(drv.machine.state.push_no_effect, 1)
        self.assertIn("empuje_sin_efecto", [e["evento"] for e in drv.machine.events])
        drv.run()  # el segundo empuje sí entra en la garra
        self.assertEqual(drv.machine.result, "agarre_completado")
        self.assertEqual(len(closes(drv)), 1)

    def test_repeated_push_without_effect_stops(self):
        w = PushWorld([cube(bearing=0.0, size=0.18)], no_effect_pushes=99)
        drv = Driver(w, cfg=push_config(solo_agarre=True))
        end = drv.run()
        self.assertIs(end.kind, ActionKind.ABORT)
        self.assertIn("empuje_sin_efecto_repetido", end.reason)
        self.assertFalse(closes(drv))
        self.assertEqual(w.pushes, 3)  # limits.max_no_effect = 2 tolerados

    def test_misaligned_in_range_does_not_push_and_realigns(self):
        machine = BehaviorMachine(push_config(solo_agarre=True), TABLE)
        idn = ident(10, 50.0)
        shape = TrackShape(1, "g1", 0, "camara_real", MODEL, "confirmada", "cubo", 0.9, 3, 3,
                           40, (idn,))
        target = TargetEstimate(1, "rojo", (100, 100, 30, 30), 0.35, 0.32, 0.8, True, 5, shape)
        machine.state = replace(BehaviorState(), stage=S.APROXIMAR, phase="acercar",
                                scope=idn.scope, last_frame_id=9, frames=1,
                                target_track=1, target_label="cubo", target_color="rojo",
                                target_size=0.32, target_ex=0.35, target_model=MODEL)
        d = machine(Percept(idn, (target,), (), 1.0), None, 50.0)
        self.assertIs(machine.stage, S.ALINEAR)
        self.assertIs(d.kind, ActionKind.MOVE)
        self.assertEqual(d.profile, "alineacion")
        self.assertNotIn("adelante", d.caps.allowed_patterns)
        self.assertIn("desalineada en rango", [e.get("motivo") for e in machine.events])


# ---------------------------------------------------------------------------
# 4 y 12. Validación de la configuración
# ---------------------------------------------------------------------------


class ValidacionTest(unittest.TestCase):
    def _grip(self, value):
        c = config(markers=False)
        c["grip"]["final_push_ms"] = value
        return autonomy_config.validate(c)

    def test_final_push_ms_range_and_type(self):
        for bad in (49, 201, 0, 120.5, 100.0, "100", True):
            with self.subTest(valor=bad), self.assertRaises(ValueError) as ctx:
                self._grip(bad)
            self.assertIn("grip.final_push_ms", str(ctx.exception))
        for good in (50, 200, None):
            self.assertEqual(self._grip(good)["grip"]["final_push_ms"], good)

    def test_final_push_cannot_exceed_automatic_cap(self):
        c = config(markers=False)
        c["limits"]["global_max_ms"] = 150
        c["grip"]["final_push_ms"] = 160
        with self.assertRaises(ValueError) as ctx:
            autonomy_config.validate(c)
        self.assertIn("global_max_ms", str(ctx.exception))

    def test_persistent_requires_solo_agarre(self):
        with self.assertRaises(ValueError) as ctx:
            validate_config({"agarre_persistente": True})
        self.assertIn("solo_agarre", str(ctx.exception))
        ok = validate_config({"agarre_persistente": True, "solo_agarre": True})
        self.assertEqual((ok["max_intentos_agarre_total"], ok["retroceso_reintento_ms"],
                          ok["max_retroceso_total_ms"]), (12, 150, 1200))
        self.assertFalse(validate_config({})["agarre_persistente"])

    def test_new_parameters_out_of_range_are_rejected(self):
        base = {"solo_agarre": True, "agarre_persistente": True}
        bad = {
            "max_intentos_agarre_total": (0, 31, 5.0, "12", True),
            "retroceso_reintento_ms": (49, 201, 150.0),
            "max_retroceso_total_ms": (199, 3001, 1200.5),
            "agarre_persistente": ("si", 1),
        }
        for key, values in bad.items():
            for value in values:
                with self.subTest(clave=key, valor=value), self.assertRaises(ValueError):
                    validate_config(dict(base, **{key: value}))
        for key, value in (("max_intentos_agarre_total", 1), ("max_intentos_agarre_total", 30),
                           ("retroceso_reintento_ms", 50), ("retroceso_reintento_ms", 200),
                           ("max_retroceso_total_ms", 200), ("max_retroceso_total_ms", 3000)):
            self.assertEqual(validate_config(dict(base, **{key: value}))[key], value)

    def test_back_pulse_cannot_exceed_automatic_cap(self):
        c = config(markers=False, solo_agarre=True, agarre_persistente=True,
                   retroceso_reintento_ms=180)
        c["limits"]["global_max_ms"] = 150
        c = autonomy_config.validate(c)
        with self.assertRaises(ValueError):
            BehaviorMachine(c, TABLE)


# ---------------------------------------------------------------------------
# 5. Verificación tras el empuje
# ---------------------------------------------------------------------------


class VerificacionTest(unittest.TestCase):
    def setUp(self):
        self.machine = BehaviorMachine(push_config(solo_agarre=True), TABLE)
        self.idn = ident(20, 60.0)

    def _percept(self, *specs):
        targets = []
        for tid, ex, size in specs:
            shape = TrackShape(tid, "g1", 0, "camara_real", MODEL, "confirmada", "cubo", 0.9,
                               3, 3, 40, (self.idn,))
            targets.append(TargetEstimate(tid, "rojo", (100, 100, 30, 30), ex, size, 0.8,
                                          size >= 0.25, 5, shape))
        return Percept(self.idn, tuple(targets), (), 1.0)

    def test_piece_left_behind_is_not_held(self):
        # «Antes» = estimación guardada antes del empuje (la pieza no se veía al cerrar).
        st = replace(BehaviorState(), before=(0.0, 0.30, "rojo", True),
                     push_estimate=(0.0, 0.30, "rojo", 1))
        klass, detail = self.machine.classify(st, self._percept((7, 0.02, 0.31)))
        self.assertEqual(klass, "no_sujeta_cerca")
        self.assertIn("quedó atrás", detail)
        # Sin empuje, la misma imagen se clasificaba como «sujeta» (regla anterior).
        old = replace(st, push_estimate=None)
        self.assertEqual(self.machine.classify(old, self._percept((7, 0.02, 0.31)))[0],
                         "sujeta")

    def test_piece_inside_the_gripper_is_still_held(self):
        st = replace(BehaviorState(), before=(0.0, 0.6, "rojo", False),
                     push_estimate=(0.0, 0.30, "rojo", 1))
        self.assertEqual(self.machine.classify(st, self._percept((7, 0.01, 0.6)))[0], "sujeta")
        # Partida en dos manchas por la quijada: no es «completa».
        two = self._percept((7, 0.01, 0.6), (8, 0.4, 0.31))
        self.assertEqual(self.machine.classify(st, two)[0], "sujeta")

    def test_hidden_piece_uses_the_estimate_saved_before_the_push(self):
        w = PushWorld([cube(bearing=0.0, size=0.18)], hide_inside=True)
        drv = Driver(w, cfg=push_config(solo_agarre=True))
        drv.run(stop=lambda d: d.kind is ActionKind.PULSE and d.motion.pattern == "atras")
        st = drv.machine.state
        self.assertIsNotNone(st.push_estimate)
        ex0, size0, color0, _ = st.push_estimate
        self.assertEqual(st.before, (ex0, size0, color0, True))
        self.assertGreaterEqual(size0, 0.30)  # medida en el punto de empuje


# ---------------------------------------------------------------------------
# 6-7. Solo agarre y «Paso a paso»
# ---------------------------------------------------------------------------


class SoloAgarreTest(unittest.TestCase):
    def test_push_close_verify_held_ends_agarre_completado(self):
        w = PushWorld([cube(bearing=8.0, size=0.18)])
        drv = Driver(w, cfg=push_config(solo_agarre=True), arm=True)
        end = drv.run()
        self.assertIs(end.kind, ActionKind.DONE, end.reason)
        self.assertEqual(drv.machine.result, "agarre_completado")
        kinds = []
        for d in actuations(drv):
            if is_push(d):
                kinds.append("empujar")
            elif d.kind is ActionKind.SERVO and d.servo.name == "garra" and d.servo.degrees < 60:
                kinds.append("cerrar")
            elif d.kind is ActionKind.PULSE and d.motion.pattern == "atras":
                kinds.append("retroceder")
        self.assertEqual(kinds[:3], ["empujar", "cerrar", "retroceder"])
        self.assertEqual(w.drives.count(("adelante", PUSH_MS)), 1)

    def test_calibrated_verification_also_ends(self):
        w = PushWorld([cube(bearing=0.0, size=0.18)])
        drv = Driver(w, cfg=push_config(solo_agarre=True, calibrated=True))
        drv.run()
        self.assertEqual(drv.machine.result, "agarre_completado")


class RejectingDriver(Driver):
    """«Paso a paso» simulado: las decisiones que cumplen ``reject`` se PROPONEN y la
    operadora las rechaza (el Runner informa ``propuesta_rechazada``; nada se envía)."""

    def __init__(self, *a, reject=is_push, **kw):
        super().__init__(*a, **kw)
        self.reject = reject
        self.rejected = []

    def step(self, dt=0.1):
        self.t += dt
        self.fid += 1
        idn = ident(self.fid, self.t)
        targets, markers = self.world.view(idn)
        percept = Percept(idn, tuple(targets), tuple(markers), 1.0)
        d = self.decide(percept, self.outcome, self.t)
        self.outcome = None
        self.log.append((d, self.base))
        if d.kind in (ActionKind.MOVE, ActionKind.PULSE, ActionKind.SERVO,
                      ActionKind.ENABLE_SERVO):
            if self.reject(d):
                self.rejected.append(d)
                self.decide.on_not_executed(d, "propuesta_rechazada", self.t)
            else:
                self.outcome = self._execute(d, percept)
        return d


class PasoAPasoTest(unittest.TestCase):
    def test_push_needs_approval_and_rejection_does_not_move(self):
        w = PushWorld([cube(bearing=0.0, size=0.18)])
        drv = RejectingDriver(w, cfg=push_config(solo_agarre=True), arm=True)
        drv.run(stop=lambda d: len(drv.rejected) >= 3, limit=600)
        first = drv.rejected[0]
        self.assertTrue(is_push(first))
        self.assertEqual(first.motion.ms, PUSH_MS)
        alts = [a.reason for a in first.alternatives]
        self.assertTrue(any("cancelar e ir a buscar" in r for r in alts), alts)
        # Rechazado tres veces: se vuelve a PROPONER con una imagen nueva, nunca se envía.
        self.assertTrue(all(is_push(d) for d in drv.rejected))
        self.assertNotIn(("adelante", PUSH_MS), w.drives)
        self.assertEqual(w.pushes, 0)
        self.assertFalse(closes(drv))
        self.assertEqual((drv.machine.stage, drv.machine.state.phase), (S.RECOGER, "empujar"))
        self.assertIsNone(drv.machine.result)


# ---------------------------------------------------------------------------
# 9-14. «Insistir hasta agarrar»
# ---------------------------------------------------------------------------


class PersistenteTest(unittest.TestCase):
    def test_three_failures_then_success_without_discarding(self):
        w = PushWorld([cube(bearing=0.0, size=0.18)], fail_closes=3)
        drv = FrameDriver(w, cfg=persistent_config(), arm=True)
        end = drv.run()
        self.assertIs(end.kind, ActionKind.DONE, end.reason)
        self.assertEqual(drv.machine.result, "agarre_completado")
        self.assertEqual(drv.machine.attempt_text(), "Intento 4 de 12")
        self.assertEqual(drv.machine.state.discarded, ())
        self.assertEqual(len(closes(drv)), 4)
        # Cada fallo: abrir → retroceder 150 ms → realinear/aproximar → empujar.
        acts = actuations(drv)
        opens = [i for i, d in enumerate(acts) if d.kind is ActionKind.SERVO
                 and d.servo.name == "garra" and d.servo.degrees == 60
                 and "volver a intentar" in d.reason]
        self.assertEqual(len(opens), 3)
        for i in opens:
            back = acts[i + 1]
            self.assertEqual((back.kind, back.motion.pattern, back.motion.ms),
                             (ActionKind.PULSE, "atras", 150))
            rest = acts[i + 2:]
            nxt_push = next(j for j, d in enumerate(rest) if is_push(d))
            self.assertTrue(all(d.stage in (S.ALINEAR, S.APROXIMAR) for d in rest[:nxt_push]))
        reasons = [d.reason for d in closes(drv)]
        self.assertIn("intento 4 de 12", reasons[-1])
        self.assertNotIn("descarte", [e["evento"] for e in drv.machine.events])
        summary = drv.machine.summary()
        self.assertEqual((summary["intentos_agarre_total"], summary["max_intentos_agarre_total"]),
                         (4, 12))

    def test_never_held_stops_exactly_at_the_total_limit(self):
        w = PushWorld([cube(bearing=0.0, size=0.18)], fail_closes=99)
        drv = Driver(w, cfg=persistent_config(max_intentos_agarre_total=3), arm=True)
        end = drv.run()
        self.assertIs(end.kind, ActionKind.DONE)
        self.assertEqual(drv.machine.result, "agotado_intentos_agarre")
        self.assertEqual(len(closes(drv)), 3)
        self.assertEqual(drv.machine.attempt_text(), "Intento 3 de 3")
        log = [d for d, _ in drv.log]
        last = max(i for i, d in enumerate(log) if d.kind in ACTS)
        # La última orden es el retroceso de la verificación del intento 3: nada después.
        self.assertEqual((log[last].motion.pattern, log[last].motion.ms), ("atras", 100))
        self.assertTrue(all(d.kind in (ActionKind.WAIT, ActionKind.DONE)
                            for d in log[last + 1:]))
        for _ in range(5):  # terminal: no emite nada más
            self.assertIs(drv.step().kind, ActionKind.DONE)
        self.assertEqual(drv.machine.state.discarded, ())

    def test_back_limit_stops_without_the_exceeding_pulse(self):
        w = PushWorld([cube(bearing=0.0, size=0.18)], fail_closes=99)
        drv = Driver(w, cfg=persistent_config(max_retroceso_total_ms=400))
        drv.run()
        self.assertEqual(drv.machine.result, "limite_retroceso")
        backs = [ms for p, ms in w.drives if p == "atras"]
        self.assertEqual(backs, [100, 150, 100])  # el siguiente (150) superaría 400
        self.assertLessEqual(sum(backs), 400)
        self.assertEqual(drv.machine.state.back_total_ms, 350)
        self.assertIn("max_retroceso_total_ms", drv.machine.state.result_reason)

    def test_without_persistence_failures_still_discard(self):
        for push in (None, PUSH_MS):
            with self.subTest(final_push_ms=push):
                w = PushWorld([cube(bearing=0.0, size=0.18)], fail_closes=99)
                cfg = push_config(push, solo_agarre=True)
                drv = Driver(w, cfg=cfg)
                drv.run()
                self.assertEqual(len(closes(drv)), 3)  # grip_max_attempts
                self.assertEqual([x.reason for x in drv.machine.state.discarded][:1],
                                 ["agarre_agotado"])
                self.assertNotEqual(drv.machine.result, "agarre_completado")
                self.assertIsNone(drv.machine.attempt_text())

    def test_persistent_paths_respect_pulse_cap_and_fresh_frames(self):
        runs = [
            (PushWorld([cube(bearing=0.0, size=0.18)], fail_closes=3), {}),
            (PushWorld([cube(bearing=8.0, size=0.18)], fail_closes=99),
             {"max_intentos_agarre_total": 4}),
            (PushWorld([cube(bearing=0.0, size=0.18)], fail_closes=99),
             {"max_retroceso_total_ms": 600}),
            (PushWorld([cube(bearing=0.0, size=0.18)], no_effect_pushes=1, fail_closes=1), {}),
        ]
        for world, extra in runs:
            with self.subTest(**{k: str(v) for k, v in extra.items()}):
                drv = FrameDriver(world, cfg=persistent_config(**extra), arm=True)
                drv.run()
                for d in drv.decisions():
                    if d.kind is ActionKind.PULSE:
                        self.assertLessEqual(d.motion.ms, 200)
                    if d.kind is ActionKind.MOVE:
                        self.assertLessEqual(d.caps.max_ms, 200)
                    if d.kind in DRIVES:
                        self.assertFalse(set(d.caps.allowed_patterns)
                                         & {"izquierda", "derecha"})
                self.assertTrue(all(ms <= 200 for _, ms in world.drives))
                # Nunca dos órdenes de movimiento sin una imagen nueva entre ellas.
                self.assertTrue(all(n >= 1 for n in drv.drive_frames), drv.drive_frames)
                pushes = [d for d in drv.decisions(ActionKind.PULSE) if is_push(d)]
                # Un solo empuje por intento (más los que no tuvieron efecto).
                self.assertLessEqual(len(pushes), len(closes(drv)) +
                                     drv.machine.summary()["empujes_sin_efecto"] + 1)

    def test_search_exhausted_ends_sin_objetivo(self):
        w = PushWorld([cube(bearing=0.0, size=0.18)], fail_closes=1, vanish_after_back=True)
        drv = Driver(w, cfg=persistent_config())
        drv.run()
        self.assertEqual(drv.machine.result, "sin_objetivo")
        turns = [d for d in drv.decisions(ActionKind.PULSE) if d.motion.pattern == "girar_derecha"]
        self.assertEqual(len(turns), 8)  # max_search_turns

    def test_cycle_timeout_ends_the_persistent_cycle(self):
        c = persistent_config()
        c["limits"]["cycle_timeout_s"] = 3
        w = PushWorld([cube(bearing=0.0, size=0.18)], fail_closes=99)
        drv = Driver(w, cfg=autonomy_config.validate(c))
        drv.run()
        self.assertEqual(drv.machine.result, "tiempo_de_ciclo_agotado")

    def test_step_by_step_with_persistence_never_discards(self):
        # En «Paso a paso» las órdenes son las mismas (cada una se aprueba); solo cambia
        # que no se descarta la pieza: la alternativa del reintento es «mantener».
        w = PushWorld([cube(bearing=0.0, size=0.18)], fail_closes=1)
        drv = Driver(w, cfg=persistent_config())
        retry = drv.run(stop=lambda d: d.kind is ActionKind.SERVO
                        and "volver a intentar" in d.reason)
        self.assertEqual(retry.servo.degrees, 60)
        self.assertTrue(all("SUJETA" in a.reason for a in retry.alternatives))
        self.assertFalse([a for a in retry.alternatives if "descartar" in a.reason])


# ---------------------------------------------------------------------------
# Brazo: base en agarre y garra abierta antes del empuje
# ---------------------------------------------------------------------------


class _Fixed:
    """Heurística mínima que devuelve una decisión fija."""

    def __init__(self, decision):
        self.decision = decision
        self.state = None
        self.stage = decision.stage
        self.not_executed = []

    def __call__(self, percept, outcome, now):
        return self.decision

    def on_not_executed(self, decision, reason, now):
        self.not_executed.append(reason)


class BrazoTest(unittest.TestCase):
    def _sequencer(self, gripper):
        machine = BehaviorMachine(push_config(solo_agarre=True), TABLE)
        push = machine._pulse(S.RECOGER, "adelante", PUSH_MS, "último tramo", "empujar").decision
        seq = ArmSequencer(_Fixed(push), ArmSettings(35, 75, 0.0, dict(CLOSES)))
        seq._started, seq._enabled, seq._commanded = True, True, 75
        seq._gripper = gripper
        return seq, push

    def _percept(self):
        return Percept(ident(1, 10.0), (), (), 1.0)

    def test_push_with_open_gripper_and_base_in_grasp_passes(self):
        seq, push = self._sequencer(60)
        self.assertIs(seq(self._percept(), None, 10.0), push)

    def test_push_with_closed_gripper_aborts_without_pulse(self):
        seq, _ = self._sequencer(45)
        d = seq(self._percept(), None, 10.0)
        self.assertIs(d.kind, ActionKind.ABORT)
        self.assertIn("empuje_con_garra_no_abierta", d.reason)
        self.assertIn("brazo:cierre_bloqueado", seq.machine.not_executed)

    def test_base_moves_to_grasp_before_the_push(self):
        seq, push = self._sequencer(60)
        seq._commanded = 35
        d = seq(self._percept(), None, 10.0)
        self.assertEqual((d.kind, d.servo), (ActionKind.SERVO, ServoIntent("base", 75)))
        self.assertIn("ángulo ordenado, no medido", d.reason)

    def test_push_outcome_without_ack_aborts(self):
        w = PushWorld([cube(bearing=0.0, size=0.18)])
        drv = Driver(w, cfg=push_config(solo_agarre=True))
        push = drv.run(stop=is_push)
        o = drv.outcome
        drv.outcome = ActuationOutcome("drive", True, "ok", "solo_tiempo", o.pattern, o.ms,
                                       None, o.submitted_at, None, None, None, None, ())
        end = drv.step()
        self.assertIs(end.kind, ActionKind.ABORT)
        self.assertIn("empuje_sin_confirmacion", end.reason)
        self.assertEqual(push.motion.ms, PUSH_MS)


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------------------
# Medidor del punto de empuje (solo lee la cámara; aquí, imágenes sintéticas)
# ---------------------------------------------------------------------------


def _medidor():
    import importlib.util

    path = ROOT / "tools" / "medicion" / "medir_punto_empuje.py"
    spec = importlib.util.spec_from_file_location("medir_punto_empuje", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MedidorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = _medidor()

    def test_border_detection_uses_three_pixels(self):
        toca = self.m.toca_borde
        self.assertFalse(toca((3, 3, 10, 10), 320, 240))
        self.assertTrue(toca((2, 50, 10, 10), 320, 240))
        self.assertTrue(toca((50, 2, 10, 10), 320, 240))
        self.assertTrue(toca((300, 50, 18, 10), 320, 240))  # 318 > 320 - 3
        self.assertFalse(toca((300, 50, 17, 10), 320, 240))
        self.assertTrue(toca((50, 228, 10, 10), 320, 240))

    def test_suggested_roi_is_1_6_times_the_box_and_clipped(self):
        self.assertEqual(self.m.roi_sugerida((140, 100, 40, 40), 320, 240),
                         (0.4, 0.367, 0.2, 0.267))  # centro (160, 120), lado 64 px
        x, y, w, h = self.m.roi_sugerida((0, 200, 40, 40), 320, 240)
        self.assertEqual((x, y), (0.0, round(188 / 240, 3)))
        self.assertLessEqual(x + w, 1.0)
        self.assertLessEqual(y + h, 1.0 + 1e-9)

    def test_valid_point_only_with_one_blob_not_touching_the_border(self):
        import numpy as np

        from ai.perception import create_perception
        from app.config import defaults as app_defaults
        from app.models import Frame

        vision = app_defaults()["vision"]
        percepcion = create_perception(vision)

        def evaluate(*rects):
            img = np.full((240, 320, 3), 40, np.uint8)
            for x0, y0, x1, y1 in rects:
                img[y0:y1, x0:x1] = (0, 0, 220)  # rojo (BGR)
            res = percepcion.process(Frame(id=1, received_at=time.monotonic(), image=img,
                                           generation="prueba"))
            h, w = res.normalized.shape[:2]
            return self.m.evaluar(res.observation.objects, "rojo", w, h)

        complete = evaluate((140, 150, 180, 190))
        self.assertEqual(complete["manchas"], 1)
        self.assertFalse(complete["toca_borde"])
        self.assertTrue(complete["valido"])
        cut = evaluate((140, 210, 180, 240))  # sale por el borde inferior
        self.assertTrue(cut["toca_borde"])
        self.assertFalse(cut["valido"])
        split = evaluate((100, 150, 130, 190), (170, 150, 200, 190))  # tapada por la quijada
        self.assertEqual(split["manchas"], 2)
        self.assertFalse(split["valido"])
        self.assertFalse(evaluate()["valido"])

    def test_tool_never_writes_configuration_or_moves_the_robot(self):
        source = (ROOT / "tools" / "medicion" / "medir_punto_empuje.py").read_text(
            encoding="utf-8")
        for forbidden in ("save(", "write_text", "json.dump", "dispatcher", "requests.",
                          "/pulse", "/servo"):
            self.assertNotIn(forbidden, source)
        self.assertIn("cap.release()", source)  # reabre la cámara en cada medición


class TextosUITest(unittest.TestCase):
    def test_every_behavior_result_has_a_clear_text_in_the_automatic_tab(self):
        from ai.comportamiento import TERMINAL_RESULTS
        from ui.tabs.automatico import RESULT_TEXT

        for result in TERMINAL_RESULTS:
            with self.subTest(resultado=result):
                self.assertIn(result, RESULT_TEXT)
                self.assertTrue(RESULT_TEXT[result].strip())
