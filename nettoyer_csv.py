#!/usr/bin/env python3
"""Nettoie un fichier CSV BRUT en homogénéisant les données.

Opération 1 : convertir le séparateur décimal de '.' (point) vers ',' (virgule).
Le séparateur de champs passe de ',' (virgule) à ';' (point-virgule) pour
éviter toute ambiguïté, conformément au standard CSV français.

Opération 2 : supprimer les lignes qui présentent moins de sept valeurs
exportables (colonnes SG01 à SG07 : enjeu_sg_01_eur à enjeu_sg_07_eur).
"""

import csv
import sys
from pathlib import Path

# Indices des colonnes SG01 à SG07 (enjeu_sg_01_eur à enjeu_sg_07_eur)
COLONNES_SG = list(range(4, 11))
NOMBRE_VALEURS_SG_REQUIS = 7


def compter_valeurs_exploitables(ligne: list, indices: list) -> int:
    return sum(1 for i in indices if i < len(ligne) and ligne[i].strip())


def cleaner_csv(fichier_entree: Path, fichier_sortie: Path) -> None:
    with open(fichier_entree, "r", encoding="utf-8", newline="") as f_in:
        reader = csv.reader(f_in, delimiter=",")
        lignes = list(reader)

    if not lignes:
        print("Erreur : le fichier est vide.")
        sys.exit(1)

    header = lignes[0]
    donnees = lignes[1:]

    # Opération 2 : filtrer les lignes avec moins de 7 valeurs SG exploitables
    avant = len(donnees)
    donnees_filtrees = [
        ligne for ligne in donnees
        if compter_valeurs_exploitables(ligne, COLONNES_SG) >= NOMBRE_VALEURS_SG_REQUIS
    ]
    apres = len(donnees_filtrees)
    supprimees = avant - apres

    with open(fichier_sortie, "w", encoding="utf-8", newline="") as f_out:
        writer = csv.writer(f_out, delimiter=";")
        # Écrire l'en-tête (Opération 1 : conversion des décimales)
        writer.writerow([champ.replace(".", ",") if champ else champ for champ in header])
        # Écrire les données filtrées (Opérations 1 + 2)
        for ligne in donnees_filtrees:
            writer.writerow([champ.replace(".", ",") if champ else champ for champ in ligne])

    print(f"Fichier nettoyé créé : {fichier_sortie}")
    print(f"Opération 2 : {supprimees} ligne(s) supprimée(s) (< 7 valeurs SG exploitables)")
    print(f"Lignes conservées : {apres}")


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
