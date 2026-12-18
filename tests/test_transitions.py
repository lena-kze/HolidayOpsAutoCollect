#!/usr/bin/env python3
"""Tests der Uebergaenge im Feiertagsdorf (frueher HolidayOpsFastTransitions).

Eigener Prozess, weil die Attrappen hier andere Spiel-Module vortaeuschen als
tests/test_mod.py. Simuliert HangarCameraSystem und HOGladeView mit denselben
privaten Methodennamen wie im Client 2.4.2.1/2.4.2.2 (laeuft mit Python 3 und 2.7).
"""
import json
import os
import shutil
import sys
import tempfile
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'modsrc'))


# --- Engine-Attrappen -------------------------------------------------------
class _FlightParams(object):
    __slots__ = ('duration', 'easing', 'motionBlur', 'route')

    def __init__(self, duration=2.0):
        self.duration = duration
        self.easing = 2
        self.motionBlur = 0.12
        self.route = None


class HangarCameraSystem(object):
    sceneDuration = 2.0

    def __init__(self):
        self.__flightParams = _FlightParams()
        self.calls = []

    def switchByCameraName(self, name, instantly=True, resetTransform=True, forceUpdate=True):
        self.__switchByCameraName(name, instantly, resetTransform, forceUpdate)

    def __switchByCameraName(self, name, instantly=True, resetTransform=True, forceUpdate=True):
        if instantly:
            self.calls.append(('instant', name))
        else:
            self.__setupFlightParams(None, 'prev')
            self.calls.append(('flight', name, self.__flightParams.duration))

    def __setupFlightParams(self, gameObject, prevCameraName):
        self.__flightParams = _FlightParams(self.sceneDuration)

    def moveCamera(self, targetPos=None, yaw=None, pitch=None, distance=None, duration=0, distConstraints=None):
        self.calls.append(('move', duration))


class _GladeModel(object):

    def __init__(self):
        self.tabSwitching = False

    def getIsTabSwitching(self):
        return self.tabSwitching

    def setIsTabSwitching(self, value):
        self.tabSwitching = value


class HOGladeView(object):

    def __init__(self):
        self.viewModel = _GladeModel()
        self.updates = []

    def __onSideBarSelected(self, tabName, menuName):
        self.__currentObject = tabName
        self.viewModel.setIsTabSwitching(True)

    def __onUpdateContentModel(self):
        self.viewModel.setIsTabSwitching(False)
        self.updates.append(self.__currentObject)

    def select(self, tabName):
        self.__onSideBarSelected(tabName, None)

    def jsFadeDone(self):
        self.__onUpdateContentModel()


class _Nav(object):
    current = None

    @classmethod
    def getCurrentObject(cls):
        return cls.current


def _installFakeModules():
    for name in ('cgf_components', 'holiday_ops', 'holiday_ops.helpers'):
        sys.modules[name] = types.ModuleType(name)
    hcm = types.ModuleType('cgf_components.hangar_camera_manager')
    hcm.HangarCameraSystem = HangarCameraSystem
    sys.modules['cgf_components.hangar_camera_manager'] = hcm
    nav = types.ModuleType('holiday_ops.helpers.navigation')
    nav.HolidayOpsNavigation = _Nav
    sys.modules['holiday_ops.helpers.navigation'] = nav


_installFakeModules()

from holidayopsautocollect import config as cfgmod  # noqa: E402
from holidayopsautocollect import transitions as hooks  # noqa: E402
from holidayopsautocollect import transitions_bar as glade_hooks  # noqa: E402


class _Base(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        cfgmod.g_config.path = os.path.join(self.tmp, 'cfg', 'config.json')
        cfgmod.g_config.values = dict(cfgmod.DEFAULTS)
        _Nav.current = 'Fir'
        HangarCameraSystem.sceneDuration = 2.0
        hooks.uninstall()
        self.assertTrue(hooks.install())

    def tearDown(self):
        hooks.uninstall()
        shutil.rmtree(self.tmp)

    def flight(self, name='Town'):
        cam = HangarCameraSystem()
        cam.switchByCameraName(name, instantly=False)
        return cam.calls[-1]


class HookTests(_Base):

    def test_fast_mode_scales_duration(self):
        cfgmod.g_config.values.update(transitionSpeed=4.0)
        self.assertEqual(self.flight(), ('flight', 'Town', 0.5))

    def test_scene_duration_scaled_too(self):
        HangarCameraSystem.sceneDuration = 3.0
        cfgmod.g_config.values.update(transitionSpeed=2.0)
        self.assertEqual(self.flight()[2], 1.5)

    def test_min_duration(self):
        HangarCameraSystem.sceneDuration = 0.1
        cfgmod.g_config.values.update(transitionSpeed=10.0)
        self.assertEqual(self.flight()[2], hooks.MIN_DURATION)

    def test_speed_one_is_vanilla(self):
        cfgmod.g_config.values.update(transitionSpeed=1.0)
        self.assertEqual(self.flight()[2], 2.0)

    def test_instant_mode(self):
        cfgmod.g_config.values.update(transitionSpeed=11.0)
        self.assertEqual(self.flight(), ('instant', 'Town'))

    def test_disabled_is_vanilla(self):
        cfgmod.g_config.values.update(enabled=False, transitionSpeed=11.0)
        self.assertEqual(self.flight(), ('flight', 'Town', 2.0))

    def test_switch_off_is_vanilla(self):
        cfgmod.g_config.values.update(fastTransitions=False, transitionSpeed=11.0)
        self.assertEqual(self.flight(), ('flight', 'Town', 2.0))

    def test_outside_village_untouched(self):
        _Nav.current = None
        cfgmod.g_config.values.update(transitionSpeed=11.0)
        self.assertEqual(self.flight(), ('flight', 'Town', 2.0))

    def test_outside_village_fast_untouched(self):
        _Nav.current = None
        cfgmod.g_config.values.update(transitionSpeed=2.0)
        self.assertEqual(self.flight()[2], 2.0)

    def test_ten_is_still_a_flight(self):
        cfgmod.g_config.values.update(transitionSpeed=10.0)
        self.assertEqual(self.flight(), ('flight', 'Town', 0.2))

    def test_without_event_package(self):
        saved = sys.modules.pop('holiday_ops.helpers.navigation')
        sys.modules['holiday_ops.helpers.navigation'] = None  # ImportError
        try:
            self.assertFalse(hooks.isHolidayOpsActive())
            self.assertEqual(self.flight()[2], 2.0)
        finally:
            sys.modules['holiday_ops.helpers.navigation'] = saved

    def test_explicit_instant_call_unchanged(self):
        cam = HangarCameraSystem()
        cam.switchByCameraName('Town', instantly=True)
        self.assertEqual(cam.calls[-1], ('instant', 'Town'))

    def test_uninstall_restores_vanilla(self):
        hooks.uninstall()
        cfgmod.g_config.values.update(transitionSpeed=11.0)
        self.assertEqual(self.flight(), ('flight', 'Town', 2.0))
        self.assertFalse(hasattr(hooks, '_targetCls') and hooks._targetCls)

    def test_install_is_idempotent(self):
        self.assertTrue(hooks.install())
        cfgmod.g_config.values.update(transitionSpeed=2.0)
        self.assertEqual(self.flight()[2], 1.0)

    def test_missing_methods_keeps_mod_inactive(self):
        hooks.uninstall()

        class Renamed(object):
            pass
        self.assertFalse(hooks.install(Renamed))

    def test_partial_install(self):
        hooks.uninstall()

        class OnlyMove(object):
            def moveCamera(self, targetPos=None, yaw=None, pitch=None, distance=None, duration=0, distConstraints=None):
                return duration
        self.assertTrue(hooks.install(OnlyMove))
        cfgmod.g_config.values.update(transitionSpeed=2.0)
        self.assertEqual(OnlyMove().moveCamera(duration=0.8), 0.4)
        hooks.uninstall()
        self.assertEqual(OnlyMove().moveCamera(duration=0.8), 0.8)


class MoveCameraTests(_Base):

    def move(self, *args, **kwargs):
        cam = HangarCameraSystem()
        cam.moveCamera(*args, **kwargs)
        return cam.calls[-1][1]

    def test_kwarg_scaled(self):
        cfgmod.g_config.values.update(transitionSpeed=4.0)
        self.assertEqual(self.move(duration=0.8), 0.2)

    def test_positional_scaled(self):
        cfgmod.g_config.values.update(transitionSpeed=2.0)
        self.assertEqual(self.move(None, None, None, None, 0.8), 0.4)

    def test_zero_stays_zero(self):
        self.assertEqual(self.move(duration=0), 0)
        self.assertEqual(self.move(), 0)

    def test_instant(self):
        cfgmod.g_config.values.update(transitionSpeed=11.0)
        self.assertEqual(self.move(duration=0.8), 0)

    def test_outside_village(self):
        _Nav.current = None
        self.assertEqual(self.move(duration=0.8), 0.8)


class GladeBarTests(_Base):

    def setUp(self):
        super(GladeBarTests, self).setUp()
        self.later = []
        self._savedCallLater = glade_hooks._callLater
        glade_hooks._callLater = lambda delay, func: self.later.append((delay, func))
        glade_hooks.uninstall()
        self.assertTrue(glade_hooks.install(HOGladeView))

    def tearDown(self):
        glade_hooks.uninstall()
        glade_hooks._callLater = self._savedCallLater
        super(GladeBarTests, self).tearDown()

    def test_bar_refills_earlier(self):
        cfgmod.g_config.values.update(transitionSpeed=3.0)
        view = HOGladeView()
        view.select('Fir')
        self.assertEqual(len(self.later), 1)
        delay, fire = self.later[0]
        self.assertAlmostEqual(delay, 0.5)
        fire()
        self.assertEqual(view.updates, ['Fir'])
        self.assertFalse(view.viewModel.getIsTabSwitching())

    def test_instant_next_frame(self):
        cfgmod.g_config.values.update(transitionSpeed=11.0)
        HOGladeView().select('Fir')
        self.assertEqual(self.later[0][0], 0.0)

    def test_js_refresh_afterwards_is_skipped_by_us(self):
        view = HOGladeView()
        view.select('Fir')
        view.jsFadeDone()           # JS war schneller
        self.later[0][1]()          # unser Timer: nichts mehr zu tun
        self.assertEqual(view.updates, ['Fir'])

    def test_speed_one_and_disabled_vanilla(self):
        cfgmod.g_config.values.update(transitionSpeed=1.0)
        HOGladeView().select('Fir')
        cfgmod.g_config.values.update(transitionSpeed=5.0, enabled=False)
        HOGladeView().select('Fir')
        self.assertEqual(self.later, [])

    def test_outside_village_vanilla(self):
        _Nav.current = None
        HOGladeView().select('Fir')
        self.assertEqual(self.later, [])

    def test_uninstall(self):
        glade_hooks.uninstall()
        HOGladeView().select('Fir')
        self.assertEqual(self.later, [])

    def test_missing_class(self):
        glade_hooks.uninstall()

        class Renamed(object):
            pass
        self.assertFalse(glade_hooks.install(Renamed))



if __name__ == '__main__':
    unittest.main(verbosity=2)
