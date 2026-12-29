#!/usr/bin/env python3
"""Nettoie un fichier CSV BRUT en homogénéisant les données.

Opération 1 : convertir le séparateur décimal de '.' (point) vers ',' (virgule).
Le séparateur de champs passe de ',' (virgule) à ';' (point-virgule) pour
éviter toute ambiguïté, conformément au standard CSV français.
"""

import csv
import sys
from pathlib import Path


def cleaner_csv(fichier_entree: Path, fichier_sortie: Path) -> None:
    with open(fichier_entree, "r", encoding="utf-8", newline="") as f_in:
        reader = csv.reader(f_in, delimiter=",")
        lignes = list(reader)

    with open(fichier_sortie, "w", encoding="utf-8", newline="") as f_out:
        writer = csv.writer(f_out, delimiter=";")
        for ligne in lignes:
            ligne_nettoyee = []
            for champ in ligne:
                champ_nettoye = champ.replace(".", ",") if champ else champ
                ligne_nettoyee.append(champ_nettoye)
            writer.writerow(ligne_nettoyee)

    print(f"Fichier nettoyé créé : {fichier_sortie}")


def main() -> None:
    if len(sys.argv) != 3:
        print(f"Usage : {sys.argv[0]} <fichier_entree.csv> <fichier_sortie.csv>")
        sys.exit(1)

    entree = Path(sys.argv[1])
    sortie = Path(sys.argv[2])

    if not entree.exists():
        print(f"Erreur : le fichier '{entree}' n'existe pas.")
        sys.exit(1)

    cleaner_csv(entree, sortie)


if __name__ == "__main__":
    main()
