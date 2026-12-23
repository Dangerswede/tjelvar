"""Ett påhittat hem som riktiga, fungerande HA-enheter i minnet."""
import os
from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACMode
from homeassistant.components.cover import CoverEntity, CoverEntityFeature as CF
from homeassistant.components.lawn_mower import LawnMowerActivity, LawnMowerEntity, LawnMowerEntityFeature as LF
from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.components.lock import LockEntity
from homeassistant.components.media_player import MediaPlayerEntity, MediaPlayerEntityFeature as M, MediaPlayerState
from homeassistant.components.scene import Scene
from homeassistant.components.sensor import SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.components.todo import TodoItem, TodoItemStatus, TodoListEntity, TodoListEntityFeature as T
from homeassistant.components.vacuum import StateVacuumEntity, VacuumActivity, VacuumEntityFeature as VF
from homeassistant.components.weather import Forecast, WeatherEntity, WeatherEntityFeature
from homeassistant.util import dt as dt_util
from datetime import timedelta

LIVE = os.path.join(os.path.dirname(__file__), "hem.txt")


def rows():
    out, cur = [], None
    for l in open(LIVE, encoding="utf8"):
        if l.startswith("- names:"):
            cur = {"name": l[8:].strip().strip("'")}
            out.append(cur)
        elif cur is not None and ":" in l:
            k, v = l.strip().split(":", 1)
            cur.setdefault(k, v.strip().strip("'\""))
    return out


class Base:
    _attr_should_poll = False

    def __init__(self, r, i):
        self.r, self._attr_name, self._attr_unique_id = r, r["name"], f"m{i}"
        self._attr_available = r["state"] != "unavailable"
        if r.get("device_class") and r["domain"] in ("sensor", "binary_sensor", "media_player"):
            self._attr_device_class = r["device_class"]


class Light(Base, LightEntity):
    _attr_supported_color_modes = {ColorMode.COLOR_TEMP, ColorMode.HS}
    _attr_color_mode = ColorMode.HS

    def __init__(self, r, i):
        super().__init__(r, i)
        self._attr_is_on, self._attr_brightness, self._attr_hs_color = r["state"] == "on", int(r.get("brightness") or 128), (30, 50)

    async def async_turn_on(self, **k):
        self._attr_is_on = True
        for a, b in k.items():
            if a == "color_temp_kelvin":
                self._attr_color_mode = ColorMode.COLOR_TEMP
            if a == "hs_color":
                self._attr_color_mode = ColorMode.HS
            setattr(self, "_attr_" + a, b)
        self.async_write_ha_state()

    async def async_turn_off(self, **k):
        self._attr_is_on = False
        self.async_write_ha_state()


class Switch(Base, SwitchEntity):
    def __init__(self, r, i):
        super().__init__(r, i)
        self._attr_is_on = r["state"] == "on"

    async def async_turn_on(self, **k):
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **k):
        self._attr_is_on = False
        self.async_write_ha_state()


class Lock(Base, LockEntity):
    _attr_is_locked = True

    async def async_lock(self, **k):
        self._attr_is_locked = True
        self.async_write_ha_state()

    async def async_unlock(self, **k):
        self._attr_is_locked = False
        self.async_write_ha_state()


class Climate(Base, ClimateEntity):
    _attr_temperature_unit = "°C"
    _attr_hvac_modes = [HVACMode.HEAT, HVACMode.OFF]
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF

    def __init__(self, r, i):
        super().__init__(r, i)
        self._attr_hvac_mode = HVACMode(r["state"])
        self._attr_target_temperature = float(r["temperature"])
        self._attr_current_temperature = float(r["current_temperature"]) if r.get("current_temperature") else None

    async def async_set_temperature(self, **k):
        self._attr_target_temperature = k["temperature"]
        self.async_write_ha_state()

    async def async_set_hvac_mode(self, m):
        self._attr_hvac_mode = m
        self.async_write_ha_state()

    async def async_turn_on(self):
        await self.async_set_hvac_mode(HVACMode.HEAT)

    async def async_turn_off(self):
        await self.async_set_hvac_mode(HVACMode.OFF)


class Player(Base, MediaPlayerEntity):
    _attr_supported_features = M.PLAY | M.PAUSE | M.VOLUME_SET | M.VOLUME_MUTE | M.NEXT_TRACK | M.PREVIOUS_TRACK | M.TURN_ON | M.TURN_OFF

    def __init__(self, r, i):
        super().__init__(r, i)
        self._attr_state = MediaPlayerState(r["state"]) if self._attr_available else None
        self._attr_volume_level = float(r.get("volume_level") or .3)
        self.log = []

    def _s(self, s):
        self._attr_state = s
        self.async_write_ha_state()

    async def async_media_play(self):
        self._s(MediaPlayerState.PLAYING)

    async def async_media_pause(self):
        self._s(MediaPlayerState.PAUSED)

    async def async_media_next_track(self):
        self.log.append("next")

    async def async_media_previous_track(self):
        self.log.append("prev")

    async def async_turn_on(self):
        self._s(MediaPlayerState.IDLE)

    async def async_turn_off(self):
        self._s(MediaPlayerState.OFF)

    async def async_set_volume_level(self, volume):
        self._attr_volume_level = volume
        self.async_write_ha_state()

    async def async_mute_volume(self, mute):
        self._attr_is_volume_muted = mute
        self.async_write_ha_state()


class Vac(Base, StateVacuumEntity):
    _attr_supported_features = VF.START | VF.RETURN_HOME | VF.STATE | VF.CLEAN_AREA
    _attr_activity = VacuumActivity.DOCKED
    cleaned = None

    async def async_start(self):
        self._attr_activity = VacuumActivity.CLEANING
        self.async_write_ha_state()

    async def async_get_segments(self):
        return []

    async def async_clean_segments(self, segment_ids, **k):
        self.cleaned = list(segment_ids)

    async def async_return_to_base(self, **k):
        self._attr_activity = VacuumActivity.RETURNING
        self.async_write_ha_state()


class Mower(Base, LawnMowerEntity):
    _attr_supported_features = LF.START_MOWING | LF.DOCK | LF.PAUSE
    _attr_activity = LawnMowerActivity.DOCKED

    def _s(self, a):
        self._attr_activity = a
        self.async_write_ha_state()

    async def async_start_mowing(self):
        self._s(LawnMowerActivity.MOWING)

    async def async_dock(self):
        self._s(LawnMowerActivity.RETURNING)

    async def async_pause(self):
        self._s(LawnMowerActivity.PAUSED)


class Cover(Base, CoverEntity):
    _attr_supported_features = CF.OPEN | CF.CLOSE | CF.SET_POSITION

    def __init__(self, r, i):
        super().__init__(r, i)
        self._p(100 if r["state"] == "open" else 0)

    def _p(self, v):
        self._attr_current_cover_position, self._attr_is_closed = v, v == 0
        if self.hass:
            self.async_write_ha_state()

    async def async_open_cover(self, **k):
        self._p(100)

    async def async_close_cover(self, **k):
        self._p(0)

    async def async_set_cover_position(self, **k):
        self._p(k["position"])


class Sens(Base, SensorEntity):
    def __init__(self, r, i):
        super().__init__(r, i)
        v = r["state"]
        dc = r.get("device_class")
        self._attr_native_unit_of_measurement = r.get("unit_of_measurement") or None
        if dc == "enum":
            self._attr_options = [v]
        try:
            v = float(v)
            v = int(v) if v == int(v) else v
        except ValueError:
            pass
        self._attr_native_value = None if v in ("unknown", "unavailable") else v
        if dc == "timestamp":
            self._attr_native_value = dt_util.now() + timedelta(minutes=95)
            self._attr_available = True


class Bin(Base, BinarySensorEntity):
    def __init__(self, r, i):
        super().__init__(r, i)
        self._attr_is_on = r["state"] == "on"


class Todo(Base, TodoListEntity):
    _attr_supported_features = T.CREATE_TODO_ITEM | T.DELETE_TODO_ITEM | T.UPDATE_TODO_ITEM

    def __init__(self, r, i):
        super().__init__(r, i)
        self._attr_todo_items = [TodoItem(summary="Smör", uid="a", status=TodoItemStatus.NEEDS_ACTION)]

    async def async_create_todo_item(self, item):
        self.n = getattr(self, "n", 0) + 1            # unikt även när något tagits bort
        item.uid = str(self.n)
        self._attr_todo_items = [*self._attr_todo_items, item]
        self.async_write_ha_state()

    async def async_update_todo_item(self, item):
        self._attr_todo_items = [item if x.uid == item.uid else x for x in self._attr_todo_items]
        self.async_write_ha_state()

    async def async_delete_todo_items(self, uids):
        self._attr_todo_items = [x for x in self._attr_todo_items if x.uid not in uids]
        self.async_write_ha_state()


class Scn(Base, Scene):
    used = 0

    async def async_activate(self, **k):
        self.used += 1


class Weather(Base, WeatherEntity):
    _attr_native_temperature_unit, _attr_native_wind_speed_unit, _attr_native_precipitation_unit = "°C", "m/s", "mm"
    _attr_condition, _attr_native_temperature, _attr_native_wind_speed = "cloudy", 1.2, 6
    _attr_supported_features = WeatherEntityFeature.FORECAST_DAILY

    async def async_forecast_daily(self):
        n = dt_util.start_of_local_day()
        return [Forecast(datetime=(n + timedelta(days=i, hours=12)).isoformat(), condition=["cloudy", "rainy", "snowy", "sunny"][i % 4], native_temperature=2 + i, native_templow=i - 3, native_precipitation=[0, 4.2, 1, 0][i % 4], native_wind_speed=5) for i in range(6)]


KINDS = {"light": Light, "switch": Switch, "lock": Lock, "climate": Climate, "media_player": Player, "vacuum": Vac, "lawn_mower": Mower, "cover": Cover, "sensor": Sens, "binary_sensor": Bin, "todo": Todo, "scene": Scn, "weather": Weather}
