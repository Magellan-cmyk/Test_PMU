"""Télécharge les courses de plat françaises du PMU au format CSV.

Exemples :
    python pmu_plat.py --debut 07/10/2026 --fin 16/10/2026
    python pmu_plat.py --debut 2026-10-07 --fin 2026-10-16 --output mes_courses.csv
"""

import argparse
import csv
import datetime as dt
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

API_URL = "https://online.turfinfo.api.pmu.fr/rest/client/61/programme/"
PAYS = "FRA"
DISCIPLINE = "PLAT"
MAX_WORKERS = 6


def parse_date(value):
    for date_format in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(value, date_format).date()
        except ValueError:
            pass
    raise argparse.ArgumentTypeError(
        f"Date invalide : {value}. Utilisez JJ/MM/AAAA ou AAAA-MM-JJ."
    )


def fetch_json(url, attempts=4):
    last_error = None
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(
                url,
                headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"},
            )
            with urllib.request.urlopen(request, timeout=40) as response:
                if response.status == 204:
                    return None
                content = response.read()
                if not content:
                    return None
                data = json.loads(content)
                if isinstance(data, dict) and data.get("service") == "application":
                    raise RuntimeError(data.get("label", "Erreur API PMU"))
                return data
        except Exception as error:
            last_error = error
            time.sleep(0.5 * (attempt + 1))
    raise last_error


def format_cents(value):
    if value is None:
        return ""
    return f"{value / 100:.2f}"


def format_euros(value):
    if value is None:
        return ""
    return f"{value:.2f}"


def join_values(values):
    return "|".join(str(value) for value in values)


def flatten_combinations(reports):
    numbers = []
    for report in reports:
        for number in report.get("combinaison", []):
            if number not in numbers:
                numbers.append(number)
    return numbers


def get_programme_races(start_date, end_date):
    races = []
    current_date = start_date
    while current_date <= end_date:
        data = fetch_json(API_URL + current_date.isoformat())
        programme = data["programme"]
        for reunion in programme["reunions"]:
            if reunion.get("pays", {}).get("code") != PAYS:
                continue
            for course in reunion["courses"]:
                if course.get("specialite") != DISCIPLINE:
                    continue
                races.append(
                    {
                        "date": current_date,
                        "reunion": reunion["numOfficiel"],
                        "course": course["numOrdre"],
                        "hippodrome": reunion["hippodrome"]["libelleCourt"],
                        "libelle": course["libelle"],
                        "dotation": course.get("montantPrix"),
                        "distance": course.get("distance"),
                        "arrivee_definitive": course.get("arriveeDefinitive", False),
                        "ordre_arrivee": course.get("ordreArrivee") or [],
                    }
                )
        current_date += dt.timedelta(days=1)
    return races


def race_url(race, suffix):
    date_pmu = race["date"].strftime("%d%m%Y")
    return f"{API_URL}{date_pmu}/R{race['reunion']}/C{race['course']}{suffix}"


def citation_map(data, bet_type):
    for item in (data or {}).get("listeCitations", []):
        if item.get("typePari") != bet_type or item.get("indisponible"):
            continue
        result = {}
        for participant in item.get("participants", []):
            citations = participant.get("citations") or []
            if citations:
                result[participant["numPmu"]] = citations[0].get("enjeu")
        return result
    return None


def extract_race(race):
    citations = fetch_json(
        race_url(race, "/citations?paris=SIMPLE_GAGNANT,SIMPLE_PLACE")
    )
    rapports = fetch_json(race_url(race, "/rapports-definitifs?combinaisonEnTableau=true"))

    sg = citation_map(citations, "SIMPLE_GAGNANT")
    sp = citation_map(citations, "SIMPLE_PLACE")

    row = {
        "date": race["date"].strftime("%d/%m/%Y"),
        "code_course": f"R{race['reunion']}C{race['course']}",
        "dotation_eur": format_euros(race["dotation"]),
        "distance_m": race["distance"] if race["distance"] is not None else "",
        "_tri": (race["date"], race["reunion"], race["course"]),
    }

    for number in range(1, 24):
        key = f"enjeu_sg_{number:02d}_eur"
        row[key] = format_cents(sg.get(number)) if sg is not None else ""
    for number in range(1, 24):
        key = f"enjeu_sp_{number:02d}_eur"
        row[key] = format_cents(sp.get(number)) if sp is not None else ""

    sg_reports = []
    sp_reports = []
    for bet in rapports or []:
        if bet.get("rembourse"):
            continue
        if bet.get("typePari") == "SIMPLE_GAGNANT":
            sg_reports = bet.get("rapports", [])
        elif bet.get("typePari") == "SIMPLE_PLACE":
            sp_reports = bet.get("rapports", [])

    row["rapport_gagnant_eur_par_euro"] = (
        join_values(
            [format_cents(report.get("dividendePourUnEuro")) for report in sg_reports]
        )
        if sg_reports
        else ""
    )
    row["num_pmu_gagnants"] = join_values(flatten_combinations(sg_reports))

    paid_numbers = flatten_combinations(sp_reports)
    arrival_groups = race["ordre_arrivee"] if race["arrivee_definitive"] else []
    ordered_paid_numbers = []
    for group in arrival_groups:
        for number in group:
            if number in paid_numbers and number not in ordered_paid_numbers:
                ordered_paid_numbers.append(number)
    for number in paid_numbers:
        if number not in ordered_paid_numbers:
            ordered_paid_numbers.append(number)
    row["num_pmu_places"] = join_values(ordered_paid_numbers)

    place_by_horse = {}
    for report in sp_reports:
        dividend = format_cents(report.get("dividendePourUnEuro"))
        for number in report.get("combinaison", []):
            place_by_horse[number] = dividend

    for index in range(3):
        row[f"arrivee_{index + 1}"] = ""
        row[f"rapport_place_{index + 1}_eur_par_euro"] = ""
        if index >= len(arrival_groups):
            continue
        group = arrival_groups[index]
        row[f"arrivee_{index + 1}"] = join_values(group)
        dividends = []
        for number in group:
            dividend = place_by_horse.get(number)
            if dividend and dividend not in dividends:
                dividends.append(dividend)
        row[f"rapport_place_{index + 1}_eur_par_euro"] = join_values(dividends)

    return row


def csv_fields():
    fields = ["date", "code_course", "dotation_eur", "distance_m"]
    fields += [f"enjeu_sg_{number:02d}_eur" for number in range(1, 24)]
    fields += [f"enjeu_sp_{number:02d}_eur" for number in range(1, 24)]
    fields += [
        "rapport_gagnant_eur_par_euro",
        "rapport_place_1_eur_par_euro",
        "rapport_place_2_eur_par_euro",
        "rapport_place_3_eur_par_euro",
    ]
    fields += [
        "num_pmu_gagnants",
        "num_pmu_places",
        "arrivee_1",
        "arrivee_2",
        "arrivee_3",
    ]
    return fields


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--debut", required=True, type=parse_date, help="Date de début")
    parser.add_argument("--fin", required=True, type=parse_date, help="Date de fin")
    parser.add_argument("--output", help="Nom du fichier CSV de sortie")
    args = parser.parse_args()

    if args.debut > args.fin:
        parser.error("La date de début doit être antérieure ou égale à la date de fin.")

    output = args.output or f"pmu_plat_{args.debut:%Y%m%d}_{args.fin:%Y%m%d}.csv"
    races = get_programme_races(args.debut, args.fin)
    print(f"Courses à extraire : {len(races)}")

    rows = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(extract_race, race): race for race in races}
        for index, future in enumerate(as_completed(futures), 1):
            race = futures[future]
            try:
                rows.append(future.result())
            except Exception as error:
                print(
                    f"Erreur {race['date']} R{race['reunion']}C{race['course']} : {error}"
                )
            if index % 20 == 0:
                print(f"{index}/{len(races)}")

    rows.sort(key=lambda row: row["_tri"])
    with open(output, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=csv_fields(), extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"CSV créé : {output} ({len(rows)} lignes)")


if __name__ == "__main__":
    main()
