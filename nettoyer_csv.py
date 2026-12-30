#!/usr/bin/env python3
"""Nettoie un fichier CSV BRUT en homogénéisant les données.

Opération 1 : convertir le séparateur décimal de '.' (point) vers ',' (virgule).
Le séparateur de champs passe de ',' (virgule) à ';' (point-virgule) pour
éviter toute ambiguïté, conformément au standard CSV français.

Opération 2 : détecter les lignes problématiques et les extraire dans un
fichier séparé pour rejeu. Une ligne est problématique si :
  - elle a moins de 7 valeurs exploitables dans les colonnes SG01 à SG07
    (enjeu_sg_01_eur à enjeu_sg_07_eur), OU
  - toutes ses valeurs SG sont inférieures à 1000 et sont des nombres
    entiers (.00) — pattern d'une mauvaise extraction (compteurs au lieu
    de montants en euros).

Les lignes valides sont écrites dans le fichier de sortie principal.
Les lignes problématiques sont écrites dans un fichier séparé.

Usage :
    python3 nettoyer_csv.py <entree.csv> <sortie.csv> <problematicas.csv>
"""

import csv
import sys
from pathlib import Path

# Indices des colonnes SG01 à SG07 (enjeu_sg_01_eur à enjeu_sg_07_eur)
COLONNES_SG = list(range(4, 11))
NOMBRE_VALEURS_SG_REQUIS = 7
SEUIL_VALEUR_SG_INCOHERENTE = 1000.0


def compter_valeurs_exploitables(ligne: list, indices: list) -> int:
    return sum(1 for i in indices if i < len(ligne) and ligne[i].strip())


def a_moins_7_valeurs_sg(ligne: list) -> bool:
    return compter_valeurs_exploitables(ligne, COLONNES_SG) < NOMBRE_VALEURS_SG_REQUIS


def valeurs_sg_entiers_inferieurs_a_seuil(ligne: list) -> bool:
    """Vrai si toutes les valeurs SG présentes sont < 1000 et entières (.00)."""
    valeurs = []
    for i in COLONNES_SG:
        if i < len(ligne) and ligne[i].strip():
            try:
                valeurs.append(float(ligne[i]))
            except ValueError:
                return False
    if not valeurs:
        return False
    if max(valeurs) >= SEUIL_VALEUR_SG_INCOHERENTE:
        return False
    for i in COLONNES_SG:
        if i < len(ligne) and ligne[i].strip():
            v = ligne[i]
            if "." in v and not v.endswith(".00"):
                return False
    return True


def est_ligne_problematique(ligne: list) -> bool:
    return a_moins_7_valeurs_sg(ligne) or valeurs_sg_entiers_inferieurs_a_seuil(ligne)


def cleaner_csv(fichier_entree: Path, fichier_sortie: Path, fichier_problematiques: Path) -> None:
    with open(fichier_entree, "r", encoding="utf-8", newline="") as f_in:
        reader = csv.reader(f_in, delimiter=",")
        lignes = list(reader)

    if not lignes:
        print("Erreur : le fichier est vide.")
        sys.exit(1)

    header = lignes[0]
    donnees = lignes[1:]

    lignes_valides = []
    lignes_problematiques = []
    nb_moins_7 = 0
    nb_incoherentes = 0

    for ligne in donnees:
        if a_moins_7_valeurs_sg(ligne):
            nb_moins_7 += 1
            lignes_problematiques.append(ligne)
        elif valeurs_sg_entiers_inferieurs_a_seuil(ligne):
            nb_incoherentes += 1
            lignes_problematiques.append(ligne)
        else:
            lignes_valides.append(ligne)

    def convertir(ligne: list) -> list:
        return [champ.replace(".", ",") if champ else champ for champ in ligne]

    # Écrire le fichier principal (lignes valides)
    with open(fichier_sortie, "w", encoding="utf-8", newline="") as f_out:
        writer = csv.writer(f_out, delimiter=";")
        writer.writerow(convertir(header))
        for ligne in lignes_valides:
            writer.writerow(convertir(ligne))

    # Écrire le fichier des lignes problématiques
    with open(fichier_problematiques, "w", encoding="utf-8", newline="") as f_out:
        writer = csv.writer(f_out, delimiter=";")
        writer.writerow(convertir(header))
        for ligne in lignes_problematiques:
            writer.writerow(convertir(ligne))

    print(f"Fichier nettoyé (lignes valides) créé : {fichier_sortie}")
    print(f"Fichier problématiques créé : {fichier_problematiques}")
    print(f"  - {nb_moins_7} ligne(s) avec < 7 valeurs SG exploitables")
    print(f"  - {nb_incoherentes} ligne(s) avec valeurs SG incohérentes (entiers < 1000)")
    print(f"Lignes valides conservées : {len(lignes_valides)}")
    print(f"Lignes problématiques extraites : {len(lignes_problematiques)}")


def main() -> None:
    if len(sys.argv) != 4:
        print(f"Usage : {sys.argv[0]} <fichier_entree.csv> <fichier_sortie.csv> <fichier_problematiques.csv>")
        sys.exit(1)

    entree = Path(sys.argv[1])
    sortie = Path(sys.argv[2])
    problematicas = Path(sys.argv[3])

    if not entree.exists():
        print(f"Erreur : le fichier '{entree}' n'existe pas.")
        sys.exit(1)

    cleaner_csv(entree, sortie, problematicas)


if __name__ == "__main__":
    main()
