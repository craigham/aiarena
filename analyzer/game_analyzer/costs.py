"""Build costs and observation type ids used by the detectors."""

LOOPS_PER_SECOND = 22.4

SIEGE_TANK_RANGE = 13.0
SIEGE_RANGE_SLACK = 2.0
DISTANT_SIEGE_DISTANCE = SIEGE_TANK_RANGE + SIEGE_RANGE_SLACK

# Observation unit type ids from the lab frame extractor (python-sc2 UnitTypeId).
UNIT_TYPE_NAMES = {
    32: "SIEGETANKSIEGED",
    33: "SIEGETANK",
    48: "MARINE",
    49: "REAPER",
    50: "GHOST",
    51: "MARAUDER",
    52: "THOR",
    53: "HELLION",
    54: "MEDIVAC",
    73: "ZEALOT",
    74: "STALKER",
    75: "HIGHTEMPLAR",
    76: "DARKTEMPLAR",
    77: "SENTRY",
    78: "PHOENIX",
    79: "CARRIER",
    80: "VOIDRAY",
    81: "WARPPRISM",
    82: "OBSERVER",
    83: "IMMORTAL",
    84: "PROBE",
    85: "NEXUS",
    59: "ASSIMILATOR",
}

SIEGE_TANK_TYPES = {32, 33, "SIEGETANK", "SIEGETANKSIEGED", "SiegeTank", "SiegeTankSieged"}
SIEGED_TANK_TYPES = {32, "SIEGETANKSIEGED", "SiegeTankSieged"}

# python-sc2 UnitTypeId townhalls, plus the lab alias that maps 85 to NEXUS.
TOWNHALL_TYPES = {
    18,
    59,
    85,
    86,
    100,
    101,
    130,
    132,
    "COMMANDCENTER",
    "ORBITALCOMMAND",
    "PLANETARYFORTRESS",
    "NEXUS",
    "HATCHERY",
    "LAIR",
    "HIVE",
    "CommandCenter",
    "OrbitalCommand",
    "PlanetaryFortress",
    "Nexus",
    "Hatchery",
    "Lair",
    "Hive",
}

STIM_HP = {
    48: 10.0,
    "MARINE": 10.0,
    "Marine": 10.0,
    51: 20.0,
    "MARAUDER": 20.0,
    "Marauder": 20.0,
}

UNIT_COSTS = {
    "MARINE": 50,
    "Marine": 50,
    "MARAUDER": 125,
    "Marauder": 125,
    "MEDIVAC": 200,
    "Medivac": 200,
    "SIEGETANK": 275,
    "SIEGETANKSIEGED": 275,
    "SiegeTank": 275,
    "SiegeTankSieged": 275,
    "REAPER": 100,
    "HELLION": 100,
    "HELLBAT": 100,
    "VIKINGFIGHTER": 150,
    "VIKINGASSAULT": 150,
    "LIBERATOR": 275,
    "CYCLONE": 175,
    "WIDOWMINE": 100,
    "THOR": 400,
    "BANSHEE": 250,
    "RAVEN": 200,
    "BATTLECRUISER": 550,
    "GHOST": 275,
    "SCV": 50,
    "ZEALOT": 100,
    "STALKER": 175,
    "SENTRY": 100,
    "ADEPT": 125,
    "IMMORTAL": 275,
    "COLOSSUS": 400,
    "PHOENIX": 250,
    "VOIDRAY": 350,
    "CARRIER": 500,
    "ORACLE": 225,
    "HIGHTEMPLAR": 150,
    "DARKTEMPLAR": 175,
    "ARCHON": 275,
    "DISRUPTOR": 250,
    "WARPPRISM": 250,
    "OBSERVER": 75,
    "PROBE": 50,
    "ZERGLING": 25,
    "BANELING": 50,
    "ROACH": 75,
    "RAVAGER": 100,
    "HYDRALISK": 150,
    "LURKER": 200,
    "MUTALISK": 175,
    "CORRUPTOR": 250,
    "ULTRALISK": 300,
    "BROODLORD": 300,
    "INFESTOR": 150,
    "VIPER": 200,
    "SWARMHOST": 200,
    "QUEEN": 150,
    "DRONE": 50,
}


def unit_cost(unit_name: str) -> int:
    if unit_name in UNIT_COSTS:
        return UNIT_COSTS[unit_name]
    return UNIT_COSTS.get(str(unit_name).upper(), 0)


def composition_cost(composition: dict | None) -> int:
    if not composition:
        return 0
    total = 0
    for name, count in composition.items():
        total += unit_cost(str(name)) * int(count)
    return total


def type_name(unit_type: object) -> str:
    if isinstance(unit_type, str):
        return unit_type
    if isinstance(unit_type, int):
        return UNIT_TYPE_NAMES.get(unit_type, str(unit_type))
    return str(unit_type)


def is_sieged_tank(unit_type: object) -> bool:
    return unit_type in SIEGED_TANK_TYPES or type_name(unit_type) in SIEGED_TANK_TYPES


def is_siege_tank(unit_type: object) -> bool:
    return unit_type in SIEGE_TANK_TYPES or type_name(unit_type) in SIEGE_TANK_TYPES


def is_townhall(unit_type: object) -> bool:
    return unit_type in TOWNHALL_TYPES or type_name(unit_type) in TOWNHALL_TYPES


def loops_to_seconds(game_loop: float) -> float:
    return float(game_loop) / LOOPS_PER_SECOND
