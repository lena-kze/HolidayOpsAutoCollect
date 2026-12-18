# Schnellere Uebergaenge im Feiertagsdorf (frueher eigener Mod
# HolidayOpsFastTransitions): Hooks in das Garagen-Kamerasystem
# (cgf_components/hangar_camera_manager.py).
#
# Vanilla-Ablauf bei einem Kategorie-Wechsel im Feiertagsdorf:
#   states.BaseState._onEntered -> switchCamera(objectName, instantly=False)
#   -> HangarCameraSystem.switchByCameraName -> __switchByCameraName
#   -> __setupFlightParams (Dauer/Easing/Route aus CameraFlightComponent der
#      Szene, Standard 2.0 s) -> __startFlight(...)
#
# Wir haengen uns nur an zwei private Methoden:
#   * __setupFlightParams: nach dem Original die Flugdauer skalieren.
#   * __switchByCameraName: im Modus "Sofort" instantly=True erzwingen.
# Alles andere (Route, Easing, FOV/DOF-Interpolation, Events) bleibt Vanilla.

import logging

logger = logging.getLogger(__name__)

MIN_DURATION = 0.05

_CLS_PREFIX = '_HangarCameraSystem'
_SETUP_FLIGHT = _CLS_PREFIX + '__setupFlightParams'
_SWITCH = _CLS_PREFIX + '__switchByCameraName'
_FLIGHT_PARAMS = _CLS_PREFIX + '__flightParams'

_originals = {}
_targetCls = None


def _getConfig():
    from holidayopsautocollect.config import g_config
    return g_config


def isHolidayOpsActive():
    """True, solange der Spieler im Feiertagsdorf navigiert.

    Das Event-Paket (holiday_ops) existiert nur waehrend des Events; ohne
    Event ist der Mod damit automatisch wirkungslos.
    """
    try:
        from holiday_ops.helpers.navigation import HolidayOpsNavigation
    except ImportError:
        return False
    try:
        return HolidayOpsNavigation.getCurrentObject() is not None
    except Exception:
        logger.debug('HolidayOpsNavigation nicht abfragbar', exc_info=True)
        return False


def _applies():
    return _getConfig().transitionsOn() and isHolidayOpsActive()


def _setupFlightParamsHook(self, *args, **kwargs):
    result = _originals[_SETUP_FLIGHT](self, *args, **kwargs)
    try:
        if _applies():
            factor = _getConfig().transitionFactor()
            if factor < 1.0:
                params = getattr(self, _FLIGHT_PARAMS, None)
                if params is not None:
                    params.duration = max(MIN_DURATION, params.duration * factor)
    except Exception:
        logger.error('Flugdauer konnte nicht angepasst werden', exc_info=True)
    return result


def _switchByCameraNameHook(self, name, instantly=True, *args, **kwargs):
    try:
        if not instantly and _applies() and _getConfig().transitionsInstant():
            instantly = True
    except Exception:
        logger.error('Sofort-Modus konnte nicht angewendet werden', exc_info=True)
    return _originals[_SWITCH](self, name, instantly, *args, **kwargs)


def _scaledDuration(duration):
    """Dauer fuer moveCamera (Marktplatz & Co.): skaliert oder 0 bei Sofort."""
    try:
        if not duration or not _applies():
            return duration
        config = _getConfig()
        if config.transitionsInstant():
            return 0
        factor = config.transitionFactor()
        if factor < 1.0:
            return max(MIN_DURATION, duration * factor)
    except Exception:
        logger.error('moveCamera-Dauer konnte nicht angepasst werden', exc_info=True)
    return duration


# Signatur Vanilla 2.4.2.1 (unveraendert in 2.4.2.2):
# moveCamera(self, targetPos=None, yaw=None, pitch=None, distance=None, duration=0, distConstraints=None)
_MOVE_DURATION_INDEX = 4


def _moveCameraHook(self, *args, **kwargs):
    if 'duration' in kwargs:
        kwargs['duration'] = _scaledDuration(kwargs['duration'])
    elif len(args) > _MOVE_DURATION_INDEX:
        args = list(args)
        args[_MOVE_DURATION_INDEX] = _scaledDuration(args[_MOVE_DURATION_INDEX])
    return _originals[_MOVE](self, *args, **kwargs)


_MOVE = 'moveCamera'

_HOOKS = (
    (_SETUP_FLIGHT, _setupFlightParamsHook),
    (_SWITCH, _switchByCameraNameHook),
    (_MOVE, _moveCameraHook),
)


def _resolveTargetClass():
    from cgf_components.hangar_camera_manager import HangarCameraSystem
    return HangarCameraSystem


def install(targetCls=None):
    global _targetCls
    if _originals:
        return True
    cls = targetCls or _resolveTargetClass()
    # Rohe Funktionen aus dem Klassen-Dict (nicht die gebundenen Methoden),
    # damit das Zuruecksetzen in uninstall() exakt den Vanilla-Zustand ergibt.
    classDict = vars(cls)
    # Jeder Hook einzeln: hat ein Client-Update eine Methode umbenannt, faellt
    # nur dieser Teil weg, statt dass etwas abstuerzt.
    for attr, hook in _HOOKS:
        original = classDict.get(attr)
        if not callable(original):
            logger.warning('HangarCameraSystem.%s nicht gefunden - dieser Hook bleibt aus', attr)
            continue
        _originals[attr] = original
        setattr(cls, attr, hook)
    if not _originals:
        return False
    _targetCls = cls
    logger.info('Kamera-Hooks installiert: %s', ', '.join(sorted(_originals)))
    return True


def uninstall():
    global _targetCls
    if _targetCls is not None:
        for attr, original in _originals.items():
            setattr(_targetCls, attr, original)
    _originals.clear()
    _targetCls = None
