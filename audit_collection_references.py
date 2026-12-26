"""Audit the frozen collection for reported observations and simple numerical proofs."""

from collections import defaultdict
from decimal import Decimal
from itertools import product
from pathlib import Path
from zipfile import ZipFile
import json


def series_key(record, tables):
    source = record["source_id"]
    if source.startswith("makstat-"):
        return source, record["scope"]
    values = next(iter(record["cells"].values()))["key"]
    return source, tuple(value for dimension, value in zip(tables[source]["coordinates"], values) if dimension != "time")


def load_observations(data):
    records = {}
    tables = {}
    for corpus in ("makstat", "eurostat"):
        with ZipFile(Path(data) / corpus / "batches.zip") as archive:
            provenance = json.loads(archive.read("provenance.json"))
        records.update(provenance["records"])
        tables.update(provenance["tables"])
    keys = {record_id: series_key(record, tables) for record_id, record in records.items()}
    visible = defaultdict(lambda: defaultdict(list))
    for record_id, record in records.items():
        for year in map(str, record["visible_years"]):
            value = Decimal(record["cells"][year]["value"])
            visible[keys[record_id]][year].append((value, record_id))
    return records, keys, visible


def explicit_equivalences():
    # Identical reported measures and scopes. The original builder verifies the
    # overlapping numerical values of the four same-provider pairs.
    pairs = []
    for sector, category in (("Бруто-домашен производ", "Бруто-домашен производ (пазарни цени)"),
                             ("Додадена вредност", "Бруто-додадена вредност (основни цени)"),
                             ("Нето-даноци на производи", "Даноци на производи, нето")):
        pairs.append((("makstat-02", f"Сектор: {sector}; Мерки: тековни цени (мил. денари)"),
                      ("makstat-17", f"Категории: {category}; Мерки: тековни цени (во милиони денари)")))
    pairs.append((("makstat-03", "Вид на музејот: Вкупно"), ("makstat-11", "Вид на музејот: Вкупно")))
    for indicator, code in (("Живородени", "LBIRTH"), ("Умрени", "DEATH")):
        pairs.append((("makstat-05", f"Показател: {indicator}; Пол: вкупно"),
                      ("eurostat-demo-gind", ("A", code, "MK"))))
    for label, code in (("вкупно", "T"), ("мажи", "M"), ("жени", "F")):
        pairs.append((("makstat-05", f"Показател: Очекувано траење на животот при раѓање; Пол: {label}"),
                      ("eurostat-demo-mlexpec", ("A", "YR", code, "Y_LT1", "MK"))))
    return pairs


def possible_equivalences():
    # These measures have similar wording but different or undocumented
    # reference dates, populations, survey definitions or revisions.
    pairs = [(("makstat-05", "Показател: Население; Пол: вкупно"),
              ("eurostat-demo-gind", ("A", "JAN", "MK")))]
    internet = ("eurostat-isoc-ci-ifp-iu", ("A", "I_IU3", "PC_IND", "IND_TOTAL", "MK"))
    for sex, scope in (("вкупно", "Вкупно лица (15-74) кои користеле интернет, последните 3 месеци"),
                       ("мажи", "Мажи"), ("жени", "Жени")):
        gender = ("makstat-05", f"Показател: Корисници на интернет (15 - 74), во (%); Пол: {sex}")
        last_three = ("makstat-20", f"Корисници на интернет - во последните 3 месеци: {scope}")
        pairs.append((gender, last_three))
        if sex == "вкупно":
            pairs.extend(((gender, internet), (last_three, internet)))
        pairs.append((("makstat-05", f"Показател: Наставници во основното образование; Пол: {sex}"),
                      ("makstat-04", f"Општина: Република Северна Македонија; Пол: {sex.capitalize()}")))
    return pairs


def aliases(key, pairs):
    return {other for pair in pairs if key in pair for other in pair if other != key}


def periods_needed(rule):
    return [str(rule["year"])] if rule["type"] == "exact" else list(map(str, rule["years"]))


def verdict_for_values(rule, values):
    if rule["type"] == "exact":
        agrees = values[0] == Decimal(rule["value"])
    else:
        agrees = values[0] > values[1] if rule["larger"] else values[0] < values[1]
    return "поткрепено" if agrees else "противречи на доказите"


def reported_observations(key, year, visible):
    return [item for series in {key} | aliases(key, explicit_equivalences())
            for item in visible[series].get(year, [])]


def rounded_bounds(value):
    half_unit = Decimal(5).scaleb(value.as_tuple().exponent - 1)
    return value - half_unit, value + half_unit


def ratio_bounds(numerator, denominator):
    low_n, high_n = rounded_bounds(numerator)
    low_d, high_d = rounded_bounds(denominator)
    if low_n < 0 or low_d <= 0:
        return None
    return Decimal(100) * low_n / high_d, Decimal(100) * high_n / low_d


def verdict_for_bounds(rule, intervals):
    low, high = intervals[0]
    if rule["type"] == "exact":
        target_low, target_high = rounded_bounds(Decimal(rule["value"]))
        if low >= target_low and high < target_high:
            return "поткрепено"
        if high < target_low or low >= target_high:
            return "противречи на доказите"
    elif rule["larger"]:
        if low > intervals[1][1]:
            return "поткрепено"
        if high <= intervals[1][0]:
            return "противречи на доказите"
    else:
        if high < intervals[1][0]:
            return "поткрепено"
        if low >= intervals[1][1]:
            return "противречи на доказите"
    return None


def next_year_proofs(key, year, visible):
    """Recover a preceding GDP level using the following year's published index."""
    source, scope = key
    if source == "makstat-17":
        alias = next((other for other in aliases(key, explicit_equivalences()) if other[0] == "makstat-02"), None)
        if alias is None:
            return []
        source, scope = alias
    if source != "makstat-02":
        return []
    sector, measure = scope.rsplit("; Мерки: ", 1)
    if measure == "тековни цени (мил. денари)":
        level = "по цени од претходната година (мил. денари)"
    elif measure == "референтна 2021 година (мил. денари)":
        level = measure
    else:
        return []
    level_key = (source, f"{sector}; Мерки: {level}")
    index_key = (source, f"{sector}; Мерки: волуменски индекси (во однос на истиот период од претходната година %)")
    target_key = (source, scope)
    # Confirm the identity on an independently visible adjacent pair in the same
    # series before using it for the withheld period.
    checks = []
    for current, levels in visible[level_key].items():
        previous = str(int(current) - 1)
        for (numerator, _), (denominator, _), (actual, _) in product(
            levels, visible[index_key].get(current, []), visible[target_key].get(previous, [])
        ):
            interval = ratio_bounds(numerator, denominator)
            if interval:
                actual_low, actual_high = rounded_bounds(actual)
                checks.append(interval[0] <= actual_high and interval[1] >= actual_low)
    following = str(int(year) + 1)
    proofs = []
    for (numerator, first), (denominator, second) in product(
        visible[level_key].get(following, []), visible[index_key].get(following, [])
    ):
        interval = ratio_bounds(numerator, denominator)
        if interval:
            proofs.append((interval, {first, second}, bool(checks) and all(checks)))
    return proofs


def population_proofs(key, year, visible):
    source, scope = key
    if source != "eurostat-demo-gind":
        return []
    population_key = (source, (scope[0], "JAN", scope[2]))
    growth_key = (source, (scope[0], "GROW", scope[2]))
    previous = str(int(year) - 1)
    following = str(int(year) + 1)
    checks = []
    for current, populations in visible[population_key].items():
        next_period = str(int(current) + 1)
        checks.extend(population + change == next_population for (population, _), (change, _), (next_population, _) in product(
            populations, visible[growth_key].get(current, []), visible[population_key].get(next_period, [])
        ))
    confirmed = bool(checks) and all(checks)
    if scope[1] == "JAN":
        return [((population + change, population + change), {first, second}, confirmed)
                for (population, first), (change, second) in product(
                    visible[population_key].get(previous, []), visible[growth_key].get(previous, [])
                )]
    if scope[1] == "GROW":
        return [((next_population - population - change, next_population - population - change), {first, second, third}, confirmed)
                for (population, first), (change, second), (next_population, third) in product(
                    visible[population_key].get(previous, []), visible[growth_key].get(previous, []), visible[population_key].get(following, [])
                )]
    if scope[1] == "NATGROW":
        births = (source, (scope[0], "LBIRTH", scope[2]))
        deaths = (source, (scope[0], "DEATH", scope[2]))
        return [((birth - death, birth - death), {first, second}, True)
                for (birth, first), (death, second) in product(
                    reported_observations(births, year, visible), reported_observations(deaths, year, visible)
                )]
    return []


def possible_derived_groups(key, year, visible):
    """Identify other specific operands that could enable an indirect proof."""
    source, scope = key
    groups = []
    if source == "makstat-02":
        sector, measure = scope.rsplit("; Мерки: ", 1)
        real = (source, f"{sector}; Мерки: референтна 2021 година (мил. денари)")
        nominal = (source, f"{sector}; Мерки: тековни цени (мил. денари)")
        total = (source, "Сектор: Бруто-домашен производ; Мерки: тековни цени (мил. денари)")
        previous = str(int(year) - 1)
        if measure.startswith("волуменски индекси"):
            groups.extend(ids | {record} for _, ids, _ in next_year_proofs(real, year, visible)
                          for _, record in visible[real].get(previous, []))
        if measure.startswith("по цени од претходната година") or measure.startswith("имплицитни дефлатори"):
            price_groups = [ids | {previous_real, previous_nominal} for _, ids, _ in next_year_proofs(real, year, visible)
                            for _, previous_real in visible[real].get(previous, [])
                            for _, previous_nominal in visible[nominal].get(previous, [])]
            if measure.startswith("имплицитни дефлатори"):
                groups.extend(group | ids for group in price_groups for _, ids, _ in next_year_proofs(nominal, year, visible))
            else:
                groups.extend(price_groups)
        if measure.startswith("учество во БДП"):
            groups.extend(first | second for _, first, _ in next_year_proofs(nominal, year, visible)
                          for _, second, _ in next_year_proofs(total, year, visible))
    if source == "eurostat-demo-gind" and scope[1] == "GROWRT":
        growth_key = (source, (scope[0], "GROW", scope[2]))
        groups.extend(ids for _, ids, _ in population_proofs(growth_key, year, visible))
    if source == "eurostat-demo-pjanind" and scope[-1] == "MK" and scope[1] in {"PC_Y0_14", "PC_Y65_MAX", "OLDDEP1"}:
        numerator = "Население на возраст 0 - 14" if scope[1] == "PC_Y0_14" else "Население на возраст 65 години и повеќе"
        denominator = "Население на возраст 15 - 64" if scope[1] == "OLDDEP1" else "Население"
        first = ("makstat-05", f"Показател: {numerator}; Пол: вкупно")
        second = ("makstat-05", f"Показател: {denominator}; Пол: вкупно")
        groups.extend({a, b} for _, a in visible[first].get(year, []) for _, b in visible[second].get(year, []))
    if source == "makstat-05" and scope.endswith("; Пол: вкупно"):
        age = {"Показател: Население на возраст 0 - 14; Пол: вкупно": "PC_Y0_14",
               "Показател: Население на возраст 65 години и повеќе; Пол: вкупно": "PC_Y65_MAX"}.get(scope)
        if age:
            share = ("eurostat-demo-pjanind", ("A", age, "MK"))
            population = ("eurostat-demo-gind", ("A", "JAN", "MK"))
            groups.extend({a, b} for _, a in visible[share].get(year, []) for _, b in visible[population].get(year, []))
        if scope == "Показател: Стапка на морталитет; Пол: вкупно":
            deaths = ("eurostat-demo-gind", ("A", "DEATH", "MK"))
            population = ("eurostat-demo-gind", ("A", "JAN", "MK"))
            groups.extend({a, b} for _, a in visible[deaths].get(year, []) for _, b in visible[population].get(year, []))
    return groups


def audit_missing_observation(case, anchor, records, keys, visible):
    detail = records[anchor]
    rule = detail["rules"][case["id"]]
    key = keys[anchor]
    periods = periods_needed(rule)
    observations = [reported_observations(key, year, visible) for year in periods]
    direct = defaultdict(set)
    uncertain = set()
    for combination in product(*observations):
        verdict = verdict_for_values(rule, [value for value, _ in combination])
        direct[verdict].add(tuple(sorted({record_id for _, record_id in combination})))
    if len(direct) == 1:
        verdict, groups = next(iter(direct.items()))
        return verdict, sorted(map(list, groups)), [], "reported-observations"
    if direct:
        uncertain.update(group for groups in direct.values() for group in groups)

    missing = [index for index, values in enumerate(observations) if not values]
    derived = defaultdict(set)
    for index in missing:
        year = periods[index]
        for alternative in aliases(key, possible_equivalences()):
            uncertain.update((record_id,) for _, record_id in visible[alternative].get(year, []))
        uncertain.update(tuple(sorted(group)) for group in possible_derived_groups(key, year, visible))
        # The pilot labour passage is a national total without the age definition
        # used in the Eurostat series. Treat a matching 2024 total as ambiguous.
        if year == "2024" and key[0] in {"eurostat-lfsa-ergan", "eurostat-lfsa-urgan"}:
            if key[1][2] == "T" and key[1][3] in {"Y15-64", "Y15-74"} and key[1][-1] == "MK":
                uncertain.add(("labour-2024",))
        if year == "2024" and key[0] == "makstat-05" and "Пол: вкупно" in key[1]:
            if any(metric in key[1] for metric in ("Вработени (население", "Невработени (население", "Стапка на активност (", "Стапка на вработеност (", "Стапка на невработеност (")):
                uncertain.add(("labour-2024",))
        if year == "2024" and key in {
            ("makstat-14", "Вид: Република Северна Македонија"),
            ("eurostat-env-wasmun", ("A", "GEN", "KG_HAB", "MK")),
        }:
            uncertain.add(("waste-2024",))
        if year == "2024" and key in {
            ("makstat-02", "Сектор: Бруто-домашен производ; Мерки: волуменски индекси (во однос на истиот период од претходната година %)"),
            ("eurostat-nama-10-gdp", ("A", "CLV_PCH_PRE", "B1GQ", "MK")),
        }:
            uncertain.add(("gdp-2024-q4",))
        if len(missing) != 1:
            continue
        proofs = next_year_proofs(key, year, visible) + population_proofs(key, year, visible)
        other = [(None, None)] if len(periods) == 1 else observations[1-index]
        for interval, proof_ids, confirmed in proofs:
            for value, record_id in other:
                intervals = [interval] if value is None else [interval, (value, value)] if index == 0 else [(value, value), interval]
                group = tuple(sorted(proof_ids | ({record_id} if record_id else set())))
                verdict = verdict_for_bounds(rule, intervals) if confirmed else None
                if verdict is None or len(group) > 3:
                    uncertain.add(group)
                else:
                    derived[verdict].add(group)
    if len(derived) == 1 and not uncertain:
        verdict, groups = next(iter(derived.items()))
        return verdict, sorted(map(list, groups)), [], "numerical-derivation"
    if derived:
        uncertain.update(group for groups in derived.values() for group in groups)
    return "недоволно докази", [], sorted(map(list, uncertain)), "reported-observations-absent"
