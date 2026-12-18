#!/usr/bin/env python3
"""Logik-Tests mit nachgebauter Engine-API (laeuft mit Python 3 und 2.7).

* collector.py wird mit einer Attrappe von GameApi getestet.
* game_api.py wird mit Attrappen der Spielmodule (Stand 2.4.2.1) getestet.
* automation.py (Dorf-Automatik: Beutel, Sparschwein, Automat, Aufwerten, Deko,
  Steves Aufgaben) mit einer eigenen Attrappe, village_api.py teilweise.
"""
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'modsrc'))


# --- adisp (synchron, gleiche Semantik wie im Client) -----------------------
def adisp_async(func):
    def wrapper(*args, **kwargs):
        def run(callback):
            kwargs['callback'] = callback
            return func(*args, **kwargs)
        return run
    return wrapper


def adisp_process(func):
    def wrapper(*args, **kwargs):
        gen = func(*args, **kwargs)
        if not hasattr(gen, 'send'):
            return gen

        def step(value):
            try:
                task = gen.send(value)
            except StopIteration:
                return
            task(step)
        step(None)
    return wrapper


def _module(name, **attrs):
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    sys.modules[name] = mod
    return mod


_module('adisp', adisp_async=adisp_async, adisp_process=adisp_process)

from holidayopsautocollect import collector, settings_ui, automation  # noqa: E402
from holidayopsautocollect import config as cfgmod  # noqa: E402
from holidayopsautocollect.translations import _TEXTS  # noqa: E402


# --- Attrappe von GameApi ----------------------------------------------------
class _Event(object):
    def __init__(self):
        self.handlers = []

    def __iadd__(self, h):
        self.handlers.append(h)
        return self

    def __isub__(self, h):
        self.handlers.remove(h)
        return self

    def __call__(self, *a):
        for h in list(self.handlers):
            h(*a)


class _PlayerEvents(object):
    def __init__(self):
        self.onAccountShowGUI = _Event()
        self.onAvatarBecomePlayer = _Event()
        self.onDisconnected = _Event()


class FakeApi(object):

    def __init__(self):
        self.t = 1000.0
        self.events = _PlayerEvents()
        self.lobby = True
        self.ready = True
        self.active = True
        self.package = True
        self.ownAvailable = True
        self.ownCd = 0
        self.ownOk = True
        self.friendService = True
        self.listOk = True
        self.friends = OrderedDict()
        self.friendOk = {}
        self.calls = []
        self.timers = {}
        self.nextTimer = 0
        self.hold = None  # gesetzt: Antwort auf collectOwn bleibt haengen

    # Zustand
    def hasEventPackage(self):
        return self.package

    def isLobby(self):
        return self.lobby

    def isReady(self):
        return self.ready

    def isEventActive(self):
        return self.active

    def now(self):
        return self.t

    def ownCollectAvailable(self):
        return self.ownAvailable

    def ownCooldown(self):
        return self.ownCd

    def collectOwn(self):
        def run(callback):
            self.calls.append('own')
            if self.hold is not None:
                self.hold.append(callback)
                return
            if self.ownOk:
                self.ownAvailable = False
                self.ownCd = 20 * 3600
            callback(self.ownOk)
        return run

    def isFriendServiceEnabled(self):
        return self.friendService

    def updateFriendList(self):
        def run(callback):
            self.calls.append('list')
            callback(self.listOk)
        return run

    def bestFriends(self):
        return self.friends

    def collectFriend(self, spaId):
        def run(callback):
            self.calls.append(('friend', spaId))
            ok = self.friendOk.get(spaId, True)
            if ok:
                self.friends[spaId]['resources_gather_cooldown'] = self.t + 24 * 3600
            callback(ok)
        return run

    def notifyFriendCollected(self):
        self.calls.append('notify')

    def callback(self, delay, func):
        self.nextTimer += 1
        self.timers[self.nextTimer] = (delay, func)
        return self.nextTimer

    def cancelCallback(self, cid):
        self.timers.pop(cid, None)

    def playerEvents(self):
        return self.events

    # Helfer
    def friend(self, spaId, cooldown=0, removed=False):
        self.friends[spaId] = {'spa_id': str(spaId), 'resources_gather_cooldown': cooldown, 'removed': removed}

    def onlyTimer(self):
        assert len(self.timers) == 1, self.timers
        return list(self.timers.values())[0]

    def fire(self):
        delay, func = self.onlyTimer()
        self.timers.clear()
        self.t += delay
        func()
        return delay


class _Base(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        cfgmod.g_config.path = os.path.join(self.tmp, 'cfg', 'config.json')
        cfgmod.g_config.values = dict(cfgmod.DEFAULTS)
        self.api = FakeApi()
        self.col = collector.AutoCollector(self.api)
        self.col.start()

    def tearDown(self):
        self.col.stop()
        shutil.rmtree(self.tmp)

    def login(self):
        self.api.events.onAccountShowGUI()
        self.assertEqual(self.api.fire(), collector.START_DELAY)


class CollectorTests(_Base):

    def test_login_collects_own_and_friends(self):
        self.api.friend(1)
        self.api.friend(2, cooldown=self.api.t + 500)
        self.api.friend(3)
        self.login()
        self.assertEqual(self.api.calls, ['own', 'list', ('friend', 1), 'notify', ('friend', 3), 'notify'])

    def test_nothing_available(self):
        self.api.ownAvailable = False
        self.api.friend(1, cooldown=self.api.t + 500)
        self.login()
        self.assertEqual(self.api.calls, ['list'])

    def test_removed_friends_skipped(self):
        self.api.ownAvailable = False
        self.api.friend(1, removed=True)
        self.login()
        self.assertEqual(self.api.calls, ['list'])

    def test_timer_on_next_friend_cooldown(self):
        self.api.ownAvailable = False
        self.api.ownCd = 5 * 3600
        self.api.friend(1, cooldown=self.api.t + 400)
        self.login()
        delay, _ = self.api.onlyTimer()
        # login() laesst START_DELAY s vergehen
        self.assertEqual(delay, 400 - collector.START_DELAY + collector.TIMER_SLACK)
        self.api.fire()
        self.assertEqual(self.api.calls, ['list', 'list', ('friend', 1), 'notify'])

    def test_day_change_while_in_garage(self):
        self.login()
        self.assertEqual(self.api.calls, ['own', 'list'])
        # Server-Tageswechsel: Timer laeuft (max. 1 h), danach ist wieder etwas da
        for _ in range(25):
            self.api.fire()
        self.api.ownAvailable = True
        self.api.ownCd = 0
        self.api.calls = []
        self.api.fire()
        self.assertEqual(self.api.calls[0], 'own')

    def test_timer_capped(self):
        self.api.ownAvailable = False
        self.api.ownCd = None
        self.login()
        self.assertEqual(self.api.onlyTimer()[0], collector.MAX_TIMER)

    def test_success_guard_prevents_double_collect(self):
        self.api.ownCd = 0  # Server-Daten noch nicht synchron: sieht weiter verfuegbar aus

        def collect():
            def run(callback):
                self.api.calls.append('own')
                callback(True)
            return run
        self.api.collectOwn = collect
        self.login()
        self.assertEqual(self.api.onlyTimer()[0], collector.SUCCESS_GUARD + collector.TIMER_SLACK)
        self.api.t += 10
        self.col.check()  # z.B. erneuter Garagenbesuch direkt danach
        self.assertEqual(self.api.calls.count('own'), 1)

    def test_error_backoff(self):
        self.api.ownOk = False
        self.login()
        self.api.t += collector.SUCCESS_GUARD + 1
        self.col.check()
        self.assertEqual(self.api.calls.count('own'), 1)
        self.api.t += collector.RETRY_INTERVAL
        self.col.check()
        self.assertEqual(self.api.calls.count('own'), 2)

    def test_friend_error_not_notified(self):
        self.api.ownAvailable = False
        self.api.friend(7)
        self.api.friendOk[7] = False
        self.login()
        self.assertEqual(self.api.calls, ['list', ('friend', 7)])

    def test_friend_list_error(self):
        self.api.ownAvailable = False
        self.api.friend(1)
        self.api.listOk = False
        self.login()
        self.assertEqual(self.api.calls, ['list'])
        self.assertTrue(self.col.hasTimer)

    def test_friend_service_disabled(self):
        self.api.friendService = False
        self.api.friend(1)
        self.login()
        self.assertEqual(self.api.calls, ['own'])

    def test_waits_until_ready(self):
        self.api.ready = False
        self.login()
        self.assertEqual(self.api.calls, [])
        self.assertEqual(self.api.onlyTimer()[0], collector.NOT_READY_DELAY)
        self.api.ready = True
        self.api.fire()
        self.assertEqual(self.api.calls, ['own', 'list'])

    def test_gives_up_when_never_ready(self):
        self.api.ready = False
        self.login()
        for _ in range(collector.NOT_READY_TRIES):
            self.api.fire()
        self.assertFalse(self.col.hasTimer)
        self.assertEqual(self.api.calls, [])

    def test_event_inactive(self):
        self.api.active = False
        self.login()
        self.assertEqual(self.api.calls, [])
        self.assertFalse(self.col.hasTimer)

    def test_not_in_lobby(self):
        self.api.lobby = False
        self.login()
        self.assertEqual(self.api.calls, [])

    def test_battle_stops_timer(self):
        self.login()
        self.assertTrue(self.col.hasTimer)
        self.api.events.onAvatarBecomePlayer()
        self.assertFalse(self.col.hasTimer)

    def test_disconnect_resets(self):
        self.api.ownOk = False
        self.login()
        self.api.events.onDisconnected()
        self.assertFalse(self.col.hasTimer)
        self.api.ownOk = True
        self.login()
        self.assertEqual(self.api.calls.count('own'), 2)

    def test_disabled(self):
        cfgmod.g_config.values.update(enabled=False)
        self.login()
        self.assertEqual(self.api.calls, [])

    def test_only_own(self):
        cfgmod.g_config.values.update(collectFriends=False)
        self.api.friend(1)
        self.login()
        self.assertEqual(self.api.calls, ['own'])

    def test_only_friends(self):
        cfgmod.g_config.values.update(collectOwn=False)
        self.api.friend(1)
        self.login()
        self.assertEqual(self.api.calls, ['list', ('friend', 1), 'notify'])

    def test_busy_blocks_parallel_run(self):
        self.api.hold = []
        self.login()
        self.col.check()
        self.assertEqual(self.api.calls, ['own'])
        self.assertTrue(self.col.isBusy)
        # Antwort kommt nie: nach BUSY_TIMEOUT wird wieder geprueft
        self.api.t += collector.BUSY_TIMEOUT + 1
        self.api.hold = None
        self.col.check()
        self.assertFalse(self.col.isBusy)

    def test_without_event_package(self):
        self.col.stop()
        api = FakeApi()
        api.package = False
        col = collector.AutoCollector(api)
        col.start()
        self.assertEqual(api.events.onAccountShowGUI.handlers, [])
        col.stop()

    def test_stop_unsubscribes(self):
        self.col.stop()
        self.assertEqual(self.api.events.onAccountShowGUI.handlers, [])
        self.assertEqual(self.api.events.onDisconnected.handlers, [])

    def test_start_idempotent(self):
        self.col.start()
        self.assertEqual(len(self.api.events.onAccountShowGUI.handlers), 1)


class HelperTests(unittest.TestCase):

    def test_due_friends(self):
        friends = OrderedDict([
            (5, {'resources_gather_cooldown': 0, 'removed': False}),
            ('6', {'resources_gather_cooldown': 99, 'removed': False}),
            (7, {'resources_gather_cooldown': 200, 'removed': False}),
            (8, {'resources_gather_cooldown': 0, 'removed': True}),
            (9, {'resources_gather_cooldown': None}),
            (10, 'kaputt'),
        ])
        self.assertEqual(collector.dueFriends(friends, 100), [5, 6, 9])
        self.assertEqual(collector.nextFriendDelay(friends, 100), 100)
        self.assertIsNone(collector.nextFriendDelay({}, 100))
        self.assertEqual(collector.dueFriends(None, 100), [])

    def test_compute_next_delay(self):
        self.assertEqual(collector.computeNextDelay([None, 0, -5]), collector.MAX_TIMER)
        self.assertEqual(collector.computeNextDelay([1]), collector.MIN_TIMER)
        self.assertEqual(collector.computeNextDelay([100, 50, None]), 50 + collector.TIMER_SLACK)
        self.assertEqual(collector.computeNextDelay([10 ** 6]), collector.MAX_TIMER)


# --- game_api gegen Attrappen der Spielmodule ---------------------------------
class _Response(object):
    def __init__(self, ok, data=None):
        self.ok, self.data = ok, data

    def isSuccess(self):
        return self.ok

    def getData(self):
        return self.data


class _Ctx(object):
    def __init__(self, spaId, waitingID=''):
        self.spaId = spaId


class FriendStateCtx(_Ctx):
    pass


class GatherFriendsResourcesCtx(_Ctx):
    pass


class _Web(object):
    def __init__(self):
        self.requests = []
        self.fail = set()

    @adisp_async
    def sendRequest(self, ctx, callback=None, allowDelay=None):
        self.requests.append((type(ctx).__name__, ctx.spaId))
        callback(_Response(type(ctx).__name__ not in self.fail))


class _Friends(object):
    isServiceEnabled = True

    def __init__(self):
        self.friendList = {42: {'name': 'Freundin'}}
        self.bestFriendList = OrderedDict()
        self.onSwitchFriendCollectingState = _Event()

    def getFriendName(self, spaId):
        return 'Kontakt%s' % spaId


class _Result(object):
    def __init__(self, success, userMsg=''):
        self.success, self.userMsg, self.sysMsgType = success, userMsg, 'Error'


class _Processor(object):
    result = _Result(True)
    count = 0

    @adisp_async
    def request(self, callback=None):
        _Processor.count += 1
        callback(_Processor.result)


class _Str(object):
    """R.strings.x.y.z() -> 'x.y.z', dyn(n) haengt n an."""
    def __init__(self, path=''):
        self.path = path

    def __getattr__(self, name):
        return _Str((self.path + '.' + name).lstrip('.'))

    def dyn(self, name):
        return getattr(self, name)

    def __call__(self):
        return self.path


class GameApiTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.web = _Web()
        cls.friends = _Friends()
        cls.messages = []
        skel = {}

        class IHolidayOpsController(object):
            pass

        class IFriendServiceController(object):
            pass

        class IWebController(object):
            pass

        class IItemsCache(object):
            pass
        skel[IFriendServiceController] = cls.friends
        skel[IWebController] = cls.web

        def push(msg, type=None, priority=None, messageData=None):
            cls.messages.append((msg, type, messageData))

        class _Config(object):
            def getFriendResources(self):
                return {'ny_amber': 50, 'ny_crystal': 50}

        for pkg in ('holiday_ops', 'holiday_ops.skeletons', 'holiday_ops.helpers', 'gui', 'gui.impl',
                    'gui.wgcg', 'gui.wgcg.friends_service', 'gui.shared', 'skeletons', 'skeletons.gui'):
            _module(pkg)
        _module('holiday_ops.skeletons.game_control', IHolidayOpsController=IHolidayOpsController,
                IFriendServiceController=IFriendServiceController)
        _module('skeletons.gui.web', IWebController=IWebController)
        _module('skeletons.gui.shared', IItemsCache=IItemsCache)
        _module('helpers', dependency=types.SimpleNamespace(instance=lambda s: skel[s])
                if hasattr(types, 'SimpleNamespace') else None)
        if sys.modules['helpers'].dependency is None:  # Python 2.7
            dep = types.ModuleType('dependency')
            dep.instance = lambda s: skel[s]
            sys.modules['helpers'].dependency = dep
        _module('gui.wgcg.friends_service.contexts', FriendStateCtx=FriendStateCtx,
                GatherFriendsResourcesCtx=GatherFriendsResourcesCtx)
        sm = _module('gui.SystemMessages', pushMessage=push,
                     SM_TYPE=types.ModuleType('SM_TYPE'))
        sm.SM_TYPE.InformationHeader, sm.SM_TYPE.ErrorSimple = 'InformationHeader', 'ErrorSimple'
        sys.modules['gui'].SystemMessages = sm
        _module('gui.impl.backport', text=lambda key, **kw: key + (repr(sorted(kw.items())) if kw else ''))
        sys.modules['gui.impl'].backport = sys.modules['gui.impl.backport']
        _module('gui.impl.gen', R=types.ModuleType('R'))
        sys.modules['gui.impl.gen'].R.strings = _Str()
        _module('gui.shared.notifications', NotificationPriorityLevel=types.ModuleType('P'))
        sys.modules['gui.shared.notifications'].NotificationPriorityLevel.MEDIUM = 'medium'
        _module('holiday_ops.helpers.ho_resource_collecting_helper',
                getHOResourceCollectingConfig=_Config,
                isCollectingAvailable=lambda forceFriend=None: forceFriend is False,
                getCollectingCooldownTime=lambda: -1)
        _module('holiday_ops.processor', CollectingResourcesProcessor=_Processor)
        from holidayopsautocollect import game_api
        cls.api = game_api.GameApi()

    def setUp(self):
        del self.web.requests[:]
        self.web.fail.clear()
        del self.messages[:]
        self.friends.onSwitchFriendCollectingState.handlers = []

    def collect(self, spaId):
        out = []
        self.api.collectFriend(spaId)(out.append)
        return out[0]

    def test_friend_visit_then_gather_and_message(self):
        self.assertTrue(self.collect(42))
        self.assertEqual(self.web.requests, [('FriendStateCtx', 42), ('GatherFriendsResourcesCtx', 42)])
        msg, mtype, data = self.messages[-1]
        self.assertEqual(mtype, 'InformationHeader')
        self.assertIn('Freundin', data['header'])
        # Reihenfolge wie Vanilla: Kristall vor Bernstein
        self.assertEqual(msg.split('\n')[0], "system_messages.holidayOps.resources.ny_crystal[('count', 50)]")

    def test_friend_name_fallback(self):
        self.collect(7)
        self.assertIn('Kontakt7', self.messages[-1][2]['header'])

    def test_friend_visit_fails(self):
        self.web.fail.add('FriendStateCtx')
        self.assertFalse(self.collect(42))
        self.assertEqual(len(self.web.requests), 1)
        self.assertEqual(self.messages, [])

    def test_friend_gather_fails(self):
        self.web.fail.add('GatherFriendsResourcesCtx')
        self.assertFalse(self.collect(42))
        self.assertEqual(self.messages[-1][1], 'ErrorSimple')

    def test_own_collect(self):
        out = []
        _Processor.result = _Result(True)
        self.api.collectOwn()(out.append)
        self.assertEqual(out, [True])
        self.assertEqual(self.messages, [])
        _Processor.result = _Result(False, 'Fehler')
        self.api.collectOwn()(out.append)
        self.assertEqual(out[-1], False)
        self.assertEqual(self.messages[-1][0], 'Fehler')

    def test_own_state(self):
        self.assertTrue(self.api.ownCollectAvailable())
        self.assertIsNone(self.api.ownCooldown())

    def test_notify(self):
        got = []
        self.friends.onSwitchFriendCollectingState += got.append
        self.api.notifyFriendCollected()
        self.assertEqual(got, [False])


class ConfigTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        cfgmod.g_config.path = os.path.join(self.tmp, 'cfg', 'config.json')
        cfgmod.g_config.values = dict(cfgmod.DEFAULTS)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_sanitize(self):
        s = cfgmod.sanitize({'enabled': 'x', 'collectOwn': 0, 'extra': 1})
        self.assertEqual(s, dict(cfgmod.DEFAULTS, collectOwn=False))
        self.assertEqual(cfgmod.sanitize(None), cfgmod.DEFAULTS)

    def test_disabled_overrides(self):
        cfgmod.g_config.values.update(enabled=False)
        self.assertFalse(cfgmod.g_config.collectOwn)
        self.assertFalse(cfgmod.g_config.collectFriends)
        self.assertFalse(cfgmod.g_config.buyQuests)
        self.assertFalse(cfgmod.g_config.isOn('openSacks'))

    def test_load_creates_default_file(self):
        cfgmod.g_config.load()
        with open(cfgmod.g_config.path) as f:
            self.assertEqual(json.load(f), cfgmod.DEFAULTS)

    def test_load_repairs_invalid_json(self):
        os.makedirs(os.path.dirname(cfgmod.g_config.path))
        with open(cfgmod.g_config.path, 'w') as f:
            f.write('{kaputt')
        self.assertEqual(cfgmod.g_config.load(), cfgmod.DEFAULTS)

    def test_transition_speed(self):
        s = cfgmod.sanitize({'transitionSpeed': 4.3})
        self.assertEqual(s['transitionSpeed'], 4.5)
        self.assertEqual(cfgmod.sanitize({'transitionSpeed': 99})['transitionSpeed'], cfgmod.SPEED_INSTANT)
        self.assertEqual(cfgmod.sanitize({'transitionSpeed': 'x'})['transitionSpeed'], 3.0)
        c = cfgmod.g_config
        c.values.update(transitionSpeed=4.0)
        self.assertAlmostEqual(c.transitionFactor(), 0.25)
        c.values.update(transitionSpeed=cfgmod.SPEED_INSTANT)
        self.assertTrue(c.transitionsInstant())
        self.assertEqual(c.transitionFactor(), 1.0)
        c.values.update(fastTransitions=False)
        self.assertFalse(c.transitionsInstant())
        c.values.update(fastTransitions=True, enabled=False)
        self.assertFalse(c.transitionsOn())

    def test_takes_over_fast_transitions_config(self):
        legacy = os.path.join(self.tmp, 'ft', 'config.json')
        os.makedirs(os.path.dirname(legacy))
        with open(legacy, 'w') as f:
            json.dump({'enabled': False, 'speed': 7.5}, f)
        values = cfgmod.g_config.load(legacyPath=legacy)
        self.assertEqual((values['fastTransitions'], values['transitionSpeed']), (False, 7.5))
        # einmalig: danach gewinnt die eigene Datei
        with open(legacy, 'w') as f:
            json.dump({'enabled': True, 'speed': 2.0}, f)
        self.assertEqual(cfgmod.g_config.load(legacyPath=legacy)['transitionSpeed'], 7.5)

    def test_legacy_instant_mode(self):
        legacy = os.path.join(self.tmp, 'ft.json')
        with open(legacy, 'w') as f:
            json.dump({'mode': 'instant'}, f)
        self.assertEqual(cfgmod.g_config.load(legacyPath=legacy)['transitionSpeed'], cfgmod.SPEED_INSTANT)
        self.assertEqual(cfgmod.legacyTransitions(os.path.join(self.tmp, 'fehlt.json')), {})

    def test_update_persists(self):
        cfgmod.g_config.update({'collectFriends': False})
        cfgmod.g_config.values = {}
        cfgmod.g_config.load()
        self.assertFalse(cfgmod.g_config.values['collectFriends'])


class SettingsUiTests(ConfigTests):

    def test_msa_roundtrip(self):
        values = cfgmod.sanitize({'enabled': False, 'collectFriends': False, 'buyQuests': False,
                                  'useGiftMachine': False, 'hangDecorations': False, 'buyCoins': True,
                                  'transitionSpeed': 6.5})
        self.assertEqual(cfgmod.sanitize(settings_ui.fromMsaSettings(settings_ui.toMsaSettings(values))), values)

    def test_template_vars(self):
        t = settings_ui.buildTemplate(cfgmod.DEFAULTS)
        names = [c.get('varName') for col in ('column1', 'column2') for c in t[col] if c.get('varName')]
        self.assertEqual(sorted(names), sorted(k for k in cfgmod.DEFAULTS if k != 'enabled'))

    def test_credits_at_the_end(self):
        t = settings_ui.buildTemplate(cfgmod.DEFAULTS)
        last = t['column2'][-1]
        self.assertEqual(last['type'], 'Label')
        self.assertIn('Lena_Kze', last['text'])

    def test_register_and_change(self):
        class Api(object):
            def setModTemplate(self, linkage, template, cb):
                self.cb = cb

            def updateModSettings(self, linkage, settings):
                self.cb(linkage, settings)  # darf die Datei nicht ueberschreiben
        api = Api()
        settings_ui.register(api)
        self.assertFalse(os.path.exists(cfgmod.g_config.path))
        api.cb('com.github.lena.holidayopsautocollect', {'enabled': True, 'collectOwn': False})
        self.assertFalse(cfgmod.g_config.collectOwn)
        api.cb('other.mod', {'collectOwn': True})
        self.assertFalse(cfgmod.g_config.collectOwn)


class _Quest(object):

    def __init__(self, currency, price, available=True):
        self.currency, self.price, self.available = currency, price, available


class VillageFakeApi(object):
    """Attrappe von village_api.VillageApi mit veraenderlichem Zustand."""

    def __init__(self, quests=(), completed=0, balance=None, ready=True):
        self.questList = list(quests)
        self.completed = completed
        self.balances = dict(balance or {})
        self.isReady = ready
        self.handlers = []
        self.log = []
        self.notified = []
        self.fail = set()
        self.answer = 0
        self.sackList = []          # [[box, level, count]]
        self.ownerLevel = 0
        self.piggy = [0, 0, 0, 0]   # tokens, completed, received, max
        self.piggyLag = False
        self.coins = 0
        self.machineFree = True
        self.objects = OrderedDict()  # name -> [level, [preis je naechste Stufe]]
        self.slots = []             # [(slotID, {toyID: dropSource})]
        self.inVillage = False
        self.hoOn = True
        self.coinCooldowns = 0      # so oft antwortet der Server noch mit COOLDOWN
        self.opening = False
        self.otherMod = False
        self.sacksElsewhere = False
        self.petElsewhere = False
        self.petGift = False
        self.petClick = False

    def subscribe(self, handler):
        self.handlers.append(handler)

    def unsubscribe(self, handler):
        self.handlers.remove(handler)

    def fire(self):
        for handler in list(self.handlers):
            handler()

    def ready(self):
        return self.isReady

    def villageOpen(self):
        return self.inVillage

    def hoReady(self):
        return self.hoOn

    def sacksHandledElsewhere(self):
        return self.sacksElsewhere or self.otherMod or self.opening

    def otherModOpensSacks(self):
        return self.otherMod

    def sackOpening(self):
        return self.opening

    def petHandledElsewhere(self):
        return self.petElsewhere

    # Haustier
    def petGiftPending(self):
        return self.petGift

    def petFirstClickPending(self):
        return self.petClick

    def claimPetGift(self, callback):
        self.log.append(('petGift',))
        self.petGift = False
        callback(True)

    def petFirstClick(self, callback):
        self.log.append(('petClick',))
        self.petClick = False
        callback(True)

    def balance(self, currency):
        return self.balances.get(currency, 0)

    # Ferdinand
    def sacks(self):
        return [tuple(s) for s in self.sackList]

    def sackOwnerLevel(self):
        return self.ownerLevel

    def openSack(self, box, callback):
        self.log.append(('sack', box))
        if 'sack' in self.fail:
            return callback(False)
        for s in self.sackList:
            if s[0] == box:
                s[2] -= 1
        callback(True)

    # Sparschwein
    def piggyStatus(self):
        return tuple(self.piggy)

    def claimPiggy(self, callback):
        self.log.append(('piggy',))
        if not self.piggyLag:
            self.piggy[2] = self.piggy[1]
        callback('piggy' not in self.fail)

    # Automat
    def coinsCount(self):
        return self.coins

    def giftMachineFree(self):
        return self.machineFree

    def applyCoin(self, callback):
        self.log.append(('coin',))
        if self.coinCooldowns:
            self.coinCooldowns -= 1
            return callback(automation.COOLDOWN)
        if 'coin' in self.fail:
            return callback(False)
        self.coins -= 1
        callback(True)

    # Muenzen kaufen
    canBuyCoins = True
    coinCost = 0

    def coinBuyingAvailable(self):
        return self.canBuyCoins

    def coinPrice(self):
        return self.coinCost

    def coinCurrencies(self):
        return ('ny_crystal', 'ny_emerald', 'ny_amber', 'ny_iron')

    def buyCoin(self, currency, callback):
        self.log.append(('buyCoin', currency))
        if 'buyCoin' in self.fail:
            return callback(False)
        self.balances[currency] -= self.coinCost
        self.coins += 1
        callback(True)

    # Aufwerten
    def upgradeCandidates(self):
        return [(name, level, prices[level]) for name, (level, prices) in self.objects.items()
                if level < len(prices)]

    def upgrade(self, name, callback):
        self.log.append(('upgrade', name))
        if 'upgrade' in self.fail:
            return callback(False)
        level, prices = self.objects[name]
        for currency, count in prices[level].items():
            self.balances[currency] -= count
        self.objects[name][0] += 1
        callback(True)

    # Deko
    def emptySlots(self):
        return list(self.slots)

    def hangToy(self, toyID, slotID, callback):
        self.log.append(('toy', toyID, slotID))
        self.slots = [s for s in self.slots if s[0] != slotID]
        callback(True)

    # Steve
    def guests(self):
        return ('guestA',)

    def quests(self, guestName):
        return self.questList

    def completedCount(self, guestName):
        return self.completed

    def isAvailable(self, quest):
        return quest.available

    def price(self, quest):
        return quest.currency, quest.price

    def buy(self, guestName, index, callback):
        self.log.append(('quest', index))
        if self.answer >= 0:
            quest = self.questList[index]
            self.balances[quest.currency] -= quest.price
            self.completed += 1
        callback(self.answer, '', {'q': index})

    def notifyPurchased(self, ext):
        self.notified.append(ext)


class AutomationTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        cfgmod.g_config.path = os.path.join(self.tmp, 'cfg', 'config.json')
        cfgmod.g_config.values = dict(cfgmod.DEFAULTS)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def make(self, api):
        self.now = [1000.0]
        self.pending = []           # [delay, func, faelligAm, id]
        ids = [0]

        def callLater(delay, func):
            ids[0] += 1
            self.pending.append([delay, func, self.now[0] + delay, ids[0]])
            return ids[0]

        def cancel(callbackID):
            self.pending[:] = [p for p in self.pending if p[3] != callbackID]

        auto = automation.VillageAutomation(apiFactory=lambda: api, callLater=callLater, cancel=cancel,
                                            clock=lambda: self.now[0])
        auto.onLobby()
        return auto

    def run_pending(self, limit=500, horizon=10.0):
        """Fuehrt alle Pruefungen aus, die innerhalb von `horizon` s faellig
        werden (laengere Pausen bleiben geplant)."""
        while limit:
            due = [p for p in self.pending if p[2] <= self.now[0] + horizon]
            if not due:
                break
            entry = min(due, key=lambda p: p[2])
            self.pending.remove(entry)
            self.now[0] = max(self.now[0], entry[2])
            entry[1]()
            limit -= 1

    def kinds(self, api):
        return [entry[0] for entry in api.log]

    # --- Steves Aufgaben ---------------------------------------------------
    def test_buys_chain_with_amber_and_iron(self):
        api = VillageFakeApi([_Quest('ny_amber', 100), _Quest('ny_iron', 50), _Quest('ny_amber', 500)],
                             balance={'ny_amber': 250, 'ny_iron': 60})
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [('quest', 0), ('quest', 1)])
        self.assertEqual(api.notified, [{'q': 0}, {'q': 1}])

    def test_never_spends_crystal_or_emerald(self):
        api = VillageFakeApi([_Quest('ny_crystal', 10), _Quest('ny_amber', 10)],
                             balance={'ny_crystal': 999, 'ny_amber': 999})
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [])

    def test_waits_until_affordable(self):
        api = VillageFakeApi([_Quest('ny_amber', 100)], balance={'ny_amber': 99})
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [])
        api.balances['ny_amber'] = 100
        api.fire()  # onBalanceUpdated
        self.run_pending()
        self.assertEqual(api.log, [('quest', 0)])

    def test_locked_quest_and_all_done(self):
        api = VillageFakeApi([_Quest('ny_amber', 1, available=False)], balance={'ny_amber': 9})
        self.make(api)
        self.run_pending()
        api2 = VillageFakeApi([_Quest('ny_amber', 1)], completed=1, balance={'ny_amber': 9})
        self.make(api2)
        self.run_pending()
        self.assertEqual(api.log + api2.log, [])

    def test_quest_server_error_pauses_only_quests(self):
        api = VillageFakeApi([_Quest('ny_amber', 1)], balance={'ny_amber': 9})
        api.answer = -1
        self.make(api)
        self.run_pending()
        api.coins = 1
        api.fire()
        self.run_pending()
        self.assertEqual(api.log, [('quest', 0), ('coin',)])
        self.assertEqual(api.notified, [])
        self.now[0] += automation.PAUSE_AFTER_ERROR + 1
        api.answer = 0
        api.fire()
        self.run_pending()
        self.assertEqual(api.log, [('quest', 0), ('coin',), ('quest', 0)])

    # --- Ferdinand ---------------------------------------------------------
    def test_opens_all_sacks_of_current_level(self):
        api = VillageFakeApi()
        api.ownerLevel = 1
        api.sackList = [['lvl1', 1, 4], ['lvl2', 2, 3]]
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [('sack', 'lvl2')] * 3)

    def test_sack_error_pauses_longer_each_time(self):
        api = VillageFakeApi()
        api.sackList = [['lvl1', 1, 2]]
        api.fail.add('sack')
        self.make(api)
        self.run_pending()
        api.fire()
        self.run_pending()
        self.assertEqual(api.log, [('sack', 'lvl1')])
        self.now[0] += automation.PAUSE_AFTER_ERROR
        api.fire()
        self.run_pending()
        self.assertEqual(len(api.log), 2)
        self.now[0] += automation.PAUSE_AFTER_ERROR  # zweite Pause ist doppelt so lang
        api.fire()
        self.run_pending()
        self.assertEqual(len(api.log), 2)
        self.now[0] += automation.PAUSE_AFTER_ERROR
        api.fail.clear()
        api.fire()
        self.run_pending()
        self.assertEqual(len(api.log), 4)

    def test_sacks_left_to_pet_auto_claim(self):
        api = VillageFakeApi()
        api.sackList = [['lvl1', 1, 2]]
        api.sacksElsewhere = True
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [])

    def test_pet_gift_then_synergy_click(self):
        api = VillageFakeApi()
        api.petGift = api.petClick = True
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [('petGift',)])
        self.now[0] += automation.PET_GUARD
        api.fire()
        self.run_pending()
        self.assertEqual(api.log, [('petGift',), ('petClick',)])

    def test_pet_left_to_pet_auto_claim(self):
        api = VillageFakeApi()
        api.petGift = api.petClick = True
        api.petElsewhere = True
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [])

    def test_pet_runs_without_holiday_event(self):
        api = VillageFakeApi()
        api.hoOn = False
        api.coins = 1
        api.petGift = True
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [('petGift',)])

    def test_pet_option_off(self):
        api = VillageFakeApi()
        api.petGift = True
        cfgmod.g_config.values['claimPetGifts'] = False
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [])

    def test_waits_while_player_in_village(self):
        api = VillageFakeApi()
        api.coins = 2
        api.inVillage = True
        self.make(api)
        self.run_pending(limit=3)
        self.assertEqual(api.log, [])
        self.assertEqual(self.pending[0][0], automation.VILLAGE_RECHECK)
        api.inVillage = False
        self.run_pending()
        self.assertEqual(api.log, [('coin',)] * 2)

    # --- Sparschwein -------------------------------------------------------
    def test_claims_piggy_bank_once(self):
        api = VillageFakeApi()
        api.piggy = [5, 2, 1, 10]
        api.piggyLag = True  # Server-Quests noch nicht synchron
        self.make(api)
        self.run_pending()
        api.fire()
        self.run_pending()
        self.assertEqual(api.log, [('piggy',)])
        api.piggy[2] = 2  # jetzt synchron
        self.now[0] += automation.PIGGY_GUARD
        api.fire()
        self.run_pending()
        self.assertEqual(api.log, [('piggy',)])

    def test_piggy_nothing_due(self):
        api = VillageFakeApi()
        api.piggy = [5, 1, 1, 10]
        self.make(api)
        self.run_pending()
        api.piggy = [None, None, None, None]
        api.fire()
        self.run_pending()
        self.assertEqual(api.log, [])

    # --- Automat -----------------------------------------------------------
    # --- Muenzen kaufen ----------------------------------------------------
    def _coinApi(self, **balance):
        api = VillageFakeApi(balance=balance)
        api.coinCost = 100
        cfgmod.g_config.values['buyCoins'] = True
        return api

    def test_buy_coins_off_by_default(self):
        self.assertFalse(cfgmod.DEFAULTS['buyCoins'])
        api = self._coinApi(ny_crystal=1000)
        cfgmod.g_config.values['buyCoins'] = False
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [])

    def test_buys_and_uses_coins_from_surplus(self):
        api = self._coinApi(ny_crystal=250, ny_emerald=120)
        self.make(api)
        self.run_pending()
        # groesster Ueberschuss zahlt; jede Muenze wird sofort eingeworfen
        self.assertEqual(api.log, [('buyCoin', 'ny_crystal'), ('coin',), ('buyCoin', 'ny_crystal'), ('coin',),
                                   ('buyCoin', 'ny_emerald'), ('coin',)])
        self.assertEqual(api.coins, 0)

    def test_buy_coins_keeps_reserve_for_upgrades_and_steve(self):
        api = self._coinApi(ny_crystal=250, ny_amber=300)
        cfgmod.g_config.values.update(upgradeObjects=False, buyQuests=False)
        api.objects['Fir'] = [0, [{'ny_crystal': 200}]]
        api.questList = [_Quest('ny_amber', 150)]
        self.make(api)
        self.run_pending()
        # Kristall: 250 - 200 Reserve < 100; Bernstein: 300 - 150 = 150 -> eine Muenze
        self.assertEqual(api.log, [('buyCoin', 'ny_amber'), ('coin',)])
        self.assertEqual(api.balances['ny_amber'], 200)

    def test_upgrades_before_buying_coins(self):
        api = self._coinApi(ny_crystal=350)
        api.objects['Fir'] = [0, [{'ny_crystal': 200}, {'ny_crystal': 1000}]]
        self.make(api)
        self.run_pending()
        # erst Stufe 1 (200), danach Reserve 1000 fuer Stufe 2 -> nichts kaufen
        self.assertEqual(api.log, [('upgrade', 'Fir')])

    def test_uses_existing_coins_before_buying(self):
        api = self._coinApi(ny_crystal=1000)
        api.coins = 1
        self.make(api)
        self.run_pending(limit=3)
        self.assertEqual(api.log[0], ('coin',))

    def test_buy_coins_needs_gift_machine_option(self):
        api = self._coinApi(ny_crystal=1000)
        cfgmod.g_config.values['useGiftMachine'] = False
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [])

    def test_buy_coins_respects_game_lock_and_price(self):
        api = self._coinApi(ny_crystal=1000)
        api.canBuyCoins = False
        self.make(api)
        self.run_pending()
        api2 = self._coinApi(ny_crystal=1000)
        api2.coinCost = 0
        self.make(api2)
        self.run_pending()
        self.assertEqual(api.log + api2.log, [])

    def test_buy_coin_error_pauses(self):
        api = self._coinApi(ny_crystal=1000)
        api.fail.add('buyCoin')
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [('buyCoin', 'ny_crystal')])

    def test_find_coin_currency(self):
        balance = {'a': 300, 'b': 300, 'c': 50}.get
        self.assertEqual(automation.findCoinCurrency(('a', 'b', 'c'), 100, balance, {'a': 100}), 'b')
        self.assertEqual(automation.findCoinCurrency(('a', 'b'), 100, balance, {}), 'a')
        self.assertIsNone(automation.findCoinCurrency(('c',), 100, balance, {}))
        self.assertIsNone(automation.findCoinCurrency(('a',), 0, balance, {}))

    def test_uses_all_coins(self):
        api = VillageFakeApi()
        api.coins = 3
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [('coin',)] * 3)

    def test_gift_machine_open_by_player(self):
        api = VillageFakeApi()
        api.coins = 3
        api.machineFree = False
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [])

    # --- Aufwerten & Deko --------------------------------------------------
    def test_upgrades_lowest_level_first_while_affordable(self):
        api = VillageFakeApi(balance={'ny_crystal': 250, 'ny_emerald': 100})
        api.objects['Fir'] = [2, [{}, {}, {'ny_crystal': 200}, {'ny_crystal': 100}]]
        api.objects['Fair'] = [1, [{}, {'ny_crystal': 100, 'ny_emerald': 100}, {'ny_crystal': 999}]]
        api.objects['Installation'] = [4, []]
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [('upgrade', 'Fair')])
        self.assertEqual(api.balances, {'ny_crystal': 150, 'ny_emerald': 0})
        api.balances['ny_crystal'] = 300
        api.fire()
        self.run_pending()
        self.assertEqual(api.log, [('upgrade', 'Fair'), ('upgrade', 'Fir'), ('upgrade', 'Fir')])

    def test_decorates_empty_slots(self):
        api = VillageFakeApi()
        api.slots = [(3, {10: 'customization_objects', 11: 'big_boxes'}), (7, {12: 'guest'})]
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [('toy', 11, 3), ('toy', 12, 7)])

    def test_order_and_switches(self):
        api = VillageFakeApi([_Quest('ny_amber', 1)], balance={'ny_amber': 9, 'ny_crystal': 9})
        api.sackList = [['lvl1', 1, 1]]
        api.piggy = [1, 1, 0, 5]
        api.coins = 1
        api.objects['Fir'] = [0, [{'ny_crystal': 1}]]
        api.slots = [(1, {5: 'guest'})]
        cfgmod.g_config.values.update(hangDecorations=False)
        self.make(api)
        self.run_pending()
        self.assertEqual(self.kinds(api), ['sack', 'piggy', 'coin', 'upgrade', 'quest'])

    def test_all_switched_off(self):
        api = VillageFakeApi([_Quest('ny_amber', 1)], balance={'ny_amber': 9})
        api.sackList = [['lvl1', 1, 1]]
        api.coins = 2
        cfgmod.g_config.values.update(buyQuests=False, openSacks=False)
        cfgmod.g_config.values.update(enabled=False)
        self.make(api)
        self.run_pending()
        api.fire()
        self.run_pending()
        self.assertEqual(api.log, [])

    def test_not_ready(self):
        api = VillageFakeApi([_Quest('ny_amber', 1)], balance={'ny_amber': 9}, ready=False)
        api.coins = 2
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [])

    def test_rate_limit(self):
        api = VillageFakeApi()
        api.coins = 100
        self.make(api)
        self.run_pending(limit=automation.RATE_LIMIT + 1)
        self.assertEqual(len(api.log), automation.RATE_LIMIT)
        self.run_pending(horizon=automation.RATE_PAUSE + 1)
        self.assertEqual(len(api.log), 100)

    def test_coin_cooldown_retries_soon(self):
        api = VillageFakeApi()
        api.coins = 2
        api.coinCooldowns = 1
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [('coin',)] * 3)
        self.assertEqual(api.coins, 0)

    def test_coin_cooldown_gives_up_after_retries(self):
        api = VillageFakeApi()
        api.coins = 1
        api.coinCooldowns = 100
        self.make(api)
        self.run_pending()
        self.assertEqual(len(api.log), automation.MAX_COOLDOWN_RETRIES + 1)
        api.coinCooldowns = 0
        self.run_pending(horizon=automation.PAUSE_AFTER_ERROR + 1)
        self.assertEqual(api.coins, 0)

    def test_retry_after_error_pause_without_event(self):
        api = VillageFakeApi()
        api.coins = 1
        api.fail.add('coin')
        self.make(api)
        self.run_pending()
        self.assertEqual(len(api.log), 1)
        api.fail.clear()
        self.run_pending(horizon=automation.PAUSE_AFTER_ERROR + 1)  # kein Ereignis noetig
        self.assertEqual(api.coins, 0)

    def test_event_during_long_pause_still_checks(self):
        api = VillageFakeApi()
        api.coins = 1
        api.fail.add('coin')
        self.make(api)
        self.run_pending()
        api.objects['Fir'] = [0, [{'ny_amber': 10}]]
        api.balances['ny_amber'] = 10
        api.fire()
        self.run_pending()
        self.assertIn(('upgrade', 'Fir'), api.log)

    def test_coins_wait_for_pet_auto_claim_sacks(self):
        api = VillageFakeApi()
        api.coins = 1
        api.otherMod = True
        api.sackList = [['lvl1', 1, 1]]
        self.make(api)
        self.run_pending(limit=3)
        self.assertEqual(api.log, [])
        api.sackList[0][2] = 0  # Pet Auto Claim hat geoeffnet
        self.run_pending()
        self.assertEqual(api.log, [('coin',)])

    def test_coins_wait_for_sacks_at_most_a_minute(self):
        api = VillageFakeApi()
        api.coins = 1
        api.otherMod = True
        api.sackList = [['lvl1', 1, 1]]
        self.make(api)
        self.run_pending(horizon=automation.SACK_DEFER_MAX + 10)
        self.assertEqual(api.log, [('coin',)])

    def test_coins_wait_while_sack_opening(self):
        api = VillageFakeApi()
        api.coins = 1
        api.opening = True
        self.make(api)
        self.run_pending(limit=3)
        self.assertEqual(api.log, [])
        api.opening = False
        self.run_pending()
        self.assertEqual(api.log, [('coin',)])

    def test_find_error_skips_task(self):
        api = VillageFakeApi()
        api.coins = 1

        def broken():
            raise RuntimeError('kaputt')
        api.sacks = broken
        self.make(api)
        self.run_pending()
        self.assertEqual(api.log, [('coin',)])

    def test_detach_unsubscribes(self):
        api = VillageFakeApi()
        auto = self.make(api)
        auto.detach()
        self.assertEqual(api.handlers, [])

    def test_no_event_package(self):
        def boom():
            raise ImportError('holiday_ops')
        auto = automation.VillageAutomation(apiFactory=boom, callLater=lambda d, f: self.fail('kein Check'))
        auto.onLobby()
        auto.schedule()


class AutomationHelperTests(unittest.TestCase):

    def test_find_sack(self):
        sacks = [('a', 1, 0), ('b', 1, 2), ('c', 2, 1)]
        self.assertEqual(automation.findSack(sacks, 0), 'b')
        self.assertEqual(automation.findSack(sacks, 1), 'c')
        self.assertIsNone(automation.findSack(sacks, 2))
        self.assertIsNone(automation.findSack([('a', 1, 0)], 0))

    def test_piggy_pending(self):
        self.assertTrue(automation.isPiggyRewardPending((3, 2, 1, 9)))
        self.assertFalse(automation.isPiggyRewardPending((3, 2, 2, 9)))
        self.assertFalse(automation.isPiggyRewardPending((None, None, None, None)))

    def test_find_upgrade(self):
        balance = {'a': 10, 'b': 5}.get
        cands = [('Fir', 3, {'a': 10}), ('Fair', 1, {'a': 1, 'b': 6}), ('Installation', 3, {'b': 5})]
        self.assertEqual(automation.findUpgrade(cands, lambda c: balance(c, 0)), 'Fir')
        self.assertIsNone(automation.findUpgrade([('Fir', 0, {})], lambda c: 0))

    def test_pick_decoration_highest_tier_random(self):
        class Rng(object):
            def choice(self, seq):
                self.seen = list(seq)
                return seq[-1]
        rng = Rng()
        slots = [(1, {}), (2, {5: 'customization_objects', 6: 'big_boxes', 7: 'big_boxes', 8: 'xyz'})]
        self.assertEqual(automation.pickDecoration(slots, rng), (7, 2))
        self.assertEqual(rng.seen, [6, 7])
        self.assertIsNone(automation.pickDecoration([], rng))


class _Slot(object):

    def __init__(self, id, type, unlockLevelID=0):
        self.id, self.type, self.unlockLevelID = id, type, unlockLevelID


class _Toy(object):

    def __init__(self, count):
        self.count = count

    def getCount(self):
        return self.count


class VillageApiTests(unittest.TestCase):
    """Die Spiel-Anbindung fuer Deko-Plaetze und Aufwerten mit Attrappen."""

    @classmethod
    def setUpClass(cls):
        _module('holiday_ops_common')

        class CustomizationObjects(object):
            ALL = ('Fir', 'Fair', 'Installation')
        _module('holiday_ops_common.ho_constants', INVALID_TOY_ID=-1, TOY_USUAL_TYPES=('ball', 'top'),
                getObjectByType=lambda t: 'Fir', CustomizationObjects=CustomizationObjects)
        from holidayopsautocollect import village_api
        cls.village_api = village_api

    def make(self, levels, slotsData, toys, descrs, config=None):
        api = object.__new__(self.village_api.VillageApi)

        class Objects(object):
            def getLevel(self, name):
                return levels[name]

            def getConfig(self):
                return config

        class Ho(object):
            customizationObjects = Objects()

            def getSlotDescrs(self):
                return descrs

            def getToyDescr(self, toyID):
                return _Descr(toyID)

        class _Descr(object):
            def __init__(self, toyID):
                self.dropSource = 'big_boxes' if toyID == 2 else 'guest'

        class Festivity(object):
            def getSlotsData(self):
                return slotsData

            def getToys(self):
                return toys

        class Items(object):
            festivity = Festivity()

        class Cache(object):
            items = Items()
        api.ho, api.itemsCache = Ho(), Cache()
        return api

    def test_empty_slots(self):
        descrs = (_Slot(0, 'top'), _Slot(1, 'ball', 3), _Slot(2, 'ball', 2), _Slot(3, 'sack_owner_hat'), None)
        slotsData = [-1, -1, 7, -1]
        toys = {0: {1: _Toy(1), 2: _Toy(0)}, 1: {2: _Toy(1)}, 2: {2: _Toy(1)}, 3: {2: _Toy(2)}}
        api = self.make({'Fir': 2}, slotsData, toys, descrs)
        self.assertEqual(api.emptySlots(), [(0, {1: 'guest'}), (3, {2: 'big_boxes'})])

    def test_upgrade_candidates(self):
        class Level(object):
            def __init__(self, price):
                self.price = price

            def getLevelPrice(self):
                return self.price

        class Descr(object):
            def __init__(self, levels):
                self.levels = levels

            def getNextLevel(self, level):
                return Level(self.levels[level + 1]) if level + 1 < len(self.levels) else None

        class Config(object):
            def getObjectByID(self, name):
                return {'Fir': Descr([{}, {'ny_crystal': 5}]), 'Fair': Descr([{}])}.get(name)
        api = self.make({'Fir': 0, 'Fair': 0, 'Installation': 0}, [], {}, (), Config())
        self.assertEqual(api.upgradeCandidates(), [('Fir', 0, {'ny_crystal': 5})])


def _fakeTabsModule():
    """Nachbau von gui.impl.common.tabs_controller + holiday_ops tabs_controller."""
    import inspect

    def tabUpdateFunc(tabName):
        def decorator(fn):
            def wrapper(self, viewModel, isFirst=False):
                fn(self, viewModel, isFirst)
            wrapper.tabName = tabName
            return wrapper
        return decorator

    class TabsController(object):
        def __init__(self):
            members = inspect.getmembers(self.__class__, lambda m: inspect.isfunction(m) or inspect.ismethod(m))
            self._tabs = dict((w.tabName, w) for _, w in members if getattr(w, 'tabName', None))

        def update(self, name, model):
            self._tabs[name](self, model)

    later = []

    class HOMainTabsController(TabsController):
        @tabUpdateFunc('friends')
        def _updateFriends(self, viewModel, _=False):
            later.append(viewModel)  # wie adisp_process: setzt spaeter

        @tabUpdateFunc('challenge')
        def _updateChallenge(self, viewModel, _=False):
            viewModel.setUnseenCount(True)

        @tabUpdateFunc('glade')
        def _updateGlade(self, viewModel, _=False):
            viewModel.setUnseenCount(True)
            viewModel.setName('glade')

    class GladeTabsController(TabsController):
        @tabUpdateFunc('fir')
        def _updateFir(self, viewModel, _=False):
            viewModel.setUnseenCount(True)

        @tabUpdateFunc('fair')
        def _updateFair(self, viewModel, _=False):
            viewModel.setUnseenCount(True)

        @tabUpdateFunc('installation')
        def _updateInstallation(self, viewModel, _=False):
            viewModel.setUnseenCount(True)

    class ChallengeTabsController(TabsController):
        @tabUpdateFunc('tournament')
        def _updateTournament(self, viewModel, _=False):
            viewModel.setUnseenCount(True)

        @tabUpdateFunc('sackOwner')
        def _updateSackOwner(self, viewModel, _=False):
            viewModel.setUnseenCount(True)

    module = types.ModuleType('fake_tabs')
    module.HOMainTabsController = HOMainTabsController
    module.GladeTabsController = GladeTabsController
    module.ChallengeTabsController = ChallengeTabsController
    module.later = later
    return module


class _TabModel(object):
    def __init__(self):
        self.unseen = None
        self.name = None

    def setUnseenCount(self, value):
        self.unseen = value

    def setName(self, name):
        self.name = name


class RedDotsTests(unittest.TestCase):

    def setUp(self):
        from holidayopsautocollect import red_dots
        self.red_dots = red_dots
        self.tmp = tempfile.mkdtemp()
        cfgmod.g_config.path = os.path.join(self.tmp, 'config.json')
        cfgmod.g_config.values = dict(cfgmod.DEFAULTS)
        self.module = _fakeTabsModule()
        self.dots = red_dots.RedDots(loader=lambda: self.module)
        self.originals = dict(self.module.HOMainTabsController.__dict__)

    def tearDown(self):
        self.dots.uninstall()
        shutil.rmtree(self.tmp)

    def unseen(self, cls, name):
        model = _TabModel()
        getattr(self.module, cls)().update(name, model)
        return model

    def test_defaults_off_nothing_changed(self):
        self.dots.sync()
        self.assertFalse(self.dots.installed)
        self.assertIs(self.module.HOMainTabsController.__dict__['_updateGlade'], self.originals['_updateGlade'])
        self.assertTrue(self.unseen('HOMainTabsController', 'glade').unseen)

    def test_decoration_switch_hides_only_decoration_dots(self):
        cfgmod.g_config.values['hideDecorationDot'] = True
        self.dots.sync()
        glade = self.unseen('HOMainTabsController', 'glade')
        self.assertFalse(glade.unseen)
        self.assertEqual(glade.name, 'glade')  # alles andere geht durch
        for name in ('fir', 'fair', 'installation'):
            self.assertFalse(self.unseen('GladeTabsController', name).unseen)
        self.assertTrue(self.unseen('HOMainTabsController', 'challenge').unseen)
        self.assertTrue(self.unseen('ChallengeTabsController', 'tournament').unseen)

    def test_challenge_switch(self):
        cfgmod.g_config.values['hideChallengeDot'] = True
        self.dots.sync()
        self.assertFalse(self.unseen('HOMainTabsController', 'challenge').unseen)
        self.assertFalse(self.unseen('ChallengeTabsController', 'tournament').unseen)
        self.assertFalse(self.unseen('ChallengeTabsController', 'sackOwner').unseen)
        self.assertTrue(self.unseen('HOMainTabsController', 'glade').unseen)

    def test_friends_switch_also_for_late_update(self):
        cfgmod.g_config.values['hideFriendsDot'] = True
        self.dots.sync()
        model = _TabModel()
        self.module.HOMainTabsController().update('friends', model)
        self.module.later[0].setUnseenCount(True)  # Freundesliste kam spaeter
        self.assertFalse(model.unseen)

    def test_switch_off_while_installed_passes_through(self):
        cfgmod.g_config.values['hideDecorationDot'] = True
        cfgmod.g_config.values['hideFriendsDot'] = True
        self.dots.sync()
        cfgmod.g_config.values['hideDecorationDot'] = False
        self.dots.sync()
        self.assertTrue(self.dots.installed)
        self.assertTrue(self.unseen('HOMainTabsController', 'glade').unseen)

    def test_all_off_restores_originals(self):
        cfgmod.g_config.values['hideChallengeDot'] = True
        self.dots.sync()
        self.assertIsNot(self.module.HOMainTabsController.__dict__['_updateChallenge'],
                         self.originals['_updateChallenge'])
        cfgmod.g_config.values['hideChallengeDot'] = False
        self.dots.sync()
        self.assertFalse(self.dots.installed)
        self.assertIs(self.module.HOMainTabsController.__dict__['_updateChallenge'],
                      self.originals['_updateChallenge'])

    def test_hide_all_switch(self):
        cfgmod.g_config.values['hideAllDots'] = True
        self.dots.sync()
        self.assertTrue(self.dots.installed)
        self.assertFalse(self.unseen('HOMainTabsController', 'glade').unseen)
        self.assertFalse(self.unseen('HOMainTabsController', 'challenge').unseen)
        self.assertFalse(self.unseen('GladeTabsController', 'fir').unseen)
        cfgmod.g_config.values['hideAllDots'] = False
        self.dots.sync()
        self.assertTrue(self.unseen('HOMainTabsController', 'glade').unseen)

    def test_master_switch_off_shows_dots(self):
        cfgmod.g_config.values['hideDecorationDot'] = True
        cfgmod.g_config.values['enabled'] = False
        self.dots.sync()
        self.assertFalse(self.dots.installed)

    def test_missing_game_module_is_ignored(self):
        def missing():
            raise ImportError('kein Event')
        dots = self.red_dots.RedDots(loader=missing)
        cfgmod.g_config.values['hideDecorationDot'] = True
        dots.sync()
        self.assertFalse(dots.installed)


class TranslationTests(unittest.TestCase):

    def test_parity(self):
        self.assertEqual(sorted(_TEXTS['de']), sorted(_TEXTS['en']))


if __name__ == '__main__':
    unittest.main(verbosity=2)
