"""Konstanter för Tjelvar."""

DOMAIN = "tjelvar"
CONF_FALLBACK = "fallback_agent"
CONF_CONFIRM = "confirm_unlock"
CONF_SHY = "ask_below"
CONF_SHORT = "short_in_room"
DEFAULT_SHY = 55          # procent: under detta frågar Tjelvar "Menade du …?" i stället för att gissa
MEMORY_SECONDS = 300      # så länge minns Tjelvar vad "den" och "där också" syftar på
