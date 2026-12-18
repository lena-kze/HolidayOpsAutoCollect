# Untere Leiste im Feiertagsdorf (Dekorationsplaetze + "Stufe steigern").
#
# Vanilla-Ablauf bei einem Bereichswechsel (ho_glade_view.HOGladeView):
#   __onSideBarSelected -> viewModel.setIsTabSwitching(True)
#   Gameface (main/bundle.js) blendet die Leiste 1500 ms aus und ruft danach
#   onUpdateContentModel -> __onUpdateContentModel fuellt die Leiste neu und
#   setzt isTabSwitching wieder auf False -> Einblenden.
#
# Die 1500 ms stecken fest im JavaScript. Statt die Ressource zu ersetzen,
# rufen wir __onUpdateContentModel aus Python einfach frueher auf (Wartezeit
# / Tempo-Faktor, bei "Sofort" im naechsten Frame). Ruft das JS spaeter noch
# einmal auf, wird nur derselbe Inhalt erneut eingetragen.

import logging
import weakref

from holidayopsautocollect import transitions as _cameraHooks

logger = logging.getLogger(__name__)

VANILLA_FADE_OUT = 1.5

_CLS_PREFIX = '_HOGladeView'
_SIDEBAR_SELECTED = _CLS_PREFIX + '__onSideBarSelected'
_UPDATE_CONTENT = _CLS_PREFIX + '__onUpdateContentModel'

_originals = {}
_targetCls = [None]


def _callLater(delay, func):
    import BigWorld
    return BigWorld.callback(delay, func)


def contentDelay(config=None):
    """Sekunden bis die Leiste neu befuellt wird, None = Vanilla lassen."""
    config = config or _cameraHooks._getConfig()
    if not config.transitionsOn():
        return None
    if config.transitionsInstant():
        return 0.0
    factor = config.transitionFactor()
    if factor >= 1.0:
        return None
    return VANILLA_FADE_OUT * factor


def _weak(view):
    try:
        return weakref.ref(view)
    except TypeError:
        return lambda: view


def _scheduleContentUpdate(view, delay):
    ref = _weak(view)

    def fire():
        target = ref()
        if target is None:
            return
        try:
            model = target.viewModel
            # Nur solange die Leiste noch auf ihren Inhalt wartet.
            if model is None or not model.getIsTabSwitching():
                return
            getattr(target, _UPDATE_CONTENT)()
        except Exception:
            logger.debug('Leiste nicht vorzeitig aktualisiert', exc_info=True)

    _callLater(delay, fire)


def _sideBarSelectedHook(self, *args, **kwargs):
    result = _originals[_SIDEBAR_SELECTED](self, *args, **kwargs)
    try:
        if _cameraHooks._applies():
            delay = contentDelay()
            if delay is not None:
                _scheduleContentUpdate(self, delay)
    except Exception:
        logger.error('Leisten-Tempo konnte nicht angewendet werden', exc_info=True)
    return result


def _resolveTargetClass():
    from holiday_ops.gui.impl.lobby.glade.ho_glade_view import HOGladeView
    return HOGladeView


def install(targetCls=None):
    if _originals:
        return True
    try:
        cls = targetCls or _resolveTargetClass()
    except ImportError:
        logger.info('Feiertagsdorf-Ansicht nicht vorhanden - Leisten-Hook bleibt aus')
        return False
    classDict = vars(cls)
    original = classDict.get(_SIDEBAR_SELECTED)
    if not callable(original) or not callable(classDict.get(_UPDATE_CONTENT)):
        logger.warning('HOGladeView-Methoden nicht gefunden - Leisten-Hook bleibt aus')
        return False
    _originals[_SIDEBAR_SELECTED] = original
    setattr(cls, _SIDEBAR_SELECTED, _sideBarSelectedHook)
    _targetCls[0] = cls
    logger.info('Leisten-Hook installiert')
    return True


def uninstall():
    cls = _targetCls[0]
    if cls is not None:
        for attr, original in _originals.items():
            setattr(cls, attr, original)
    _originals.clear()
    _targetCls[0] = None
