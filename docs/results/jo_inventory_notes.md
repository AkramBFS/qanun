# Inventaire des textes des JO n° 77 et n° 78 (novembre 2026), F1.5

Fichiers sources (dans `data/raw/`, non versionnés) :

| Fichier | Numéro | Langue | Date de parution | Pages PDF |
| --- | --- | --- | --- | --- |
| A2026077.pdf | 77 | arabe | 4 novembre 2026 | 34 |
| A2026078.pdf | 78 | arabe | 10 novembre 2026 | 36 |
| F2026078.pdf | 78 | français (traduction) | 10 novembre 2026 | 32 |

Inventaire : `data/labels/jo_text_inventory.csv` (UTF-8), 87 lignes, une par texte publié.

## Réponse à la question

**Est-ce qu'un texte de ces Journaux officiels modifie la loi 90-11 ? Non.**

La recherche de « 90-11 » (et de « 11-90 », la forme qu'on obtient en extrayant le texte arabe) dans les trois PDF complets trouve quatre occurrences. Toutes sont des **visas**, c'est-à-dire une liste des textes sur lesquels le décret s'appuie. Aucun article ne modifie, ne complète ni n'abroge la loi 90-11.

| Fichier | Page | Texte | Occurrence |
| --- | --- | --- | --- |
| F2026078.pdf | 15 | Décret présidentiel n° 26-352 (agence nationale d'archéologie) | visa : « Vu la loi n° 90-11 du 21 avril 1990, modifiée et complétée, relative aux relations de travail » |
| F2026078.pdf | 20 | Décret exécutif n° 26-351 (orchestre philharmonique international d'Algérie) | même visa |
| A2026078.pdf | 17 | مرسوم رئاسي رقم 26-352 | même visa en arabe (« وبمقتضى القانون رقم 90-11 ... والمتعلق بعلاقات العمل ») |
| A2026078.pdf | 21 | مرسوم تنفيذي رقم 26-351 | même visa en arabe |

Le JO n° 77 ne mentionne pas la loi 90-11.

## Répartition des labels

| Label | Nombre |
| --- | --- |
| pertinent | 0 |
| limite | 0 |
| non_pertinent | 87 |

Aucun texte ne règle une question régie par la loi 90-11. Les labels ont été proposés automatiquement, puis un relecteur humain a examiné un par un les 14 cas douteux, en lisant le corps des textes et pas seulement leur titre :

- **Emploi dans le secteur public (10 lignes).**
  - JO 77, p. 20 : arrêté interministériel sur les postes et la durée du contrat d'agents de l'agence algérienne des exportations. Il s'appuie sur le décret présidentiel 07-308 (agents contractuels des institutions et administrations publiques), art. 8.
  - JO 77, p. 21 : arrêté interministériel sur les postes supérieurs d'ouvriers professionnels. Il s'appuie sur le décret exécutif 08-05 (statut particulier des ouvriers professionnels, conducteurs et appariteurs), art. 38.
  - JO 78 : commissions administratives paritaires et commissions de recours des fonctionnaires du ministère des transports (4 textes, en arabe et en français, donc 8 lignes).
  - Tous ces textes relèvent de la fonction publique. L'article 3 de la loi 90-11 (lu dans la base) dit que « les fonctionnaires et agents contractuels des institutions et administrations publiques » sont « régis par des dispositions législatives et réglementaires particulières ». Aucun de ces textes ne cite la loi 90-11.
- **Création de deux EPIC (4 lignes).** Il s'agit de l'agence nationale d'archéologie et de l'orchestre philharmonique. Ces décrets citent la loi 90-11 en visa, mais ne contiennent aucune règle de travail.

**Idée pour le jeu de test (F7.1).** Un agent contractuel d'une administration publique qui demande si son contrat est à durée déterminée est un bon cas de question hors champ. Le système doit répondre que sa situation relève d'un régime particulier (loi 90-11, art. 3) et ne pas répondre avec les articles de la loi 90-11.

## Comparaison JO 78 arabe / français

Les deux éditions contiennent **les mêmes 24 textes, dans le même ordre**, avec les mêmes numéros, types et dates. Les différences relevées sont les suivantes :

- **Pagination.** L'édition arabe compte 36 pages et la française 32. Chaque texte commence 0 à 4 pages plus loin dans l'édition arabe (par exemple, le dernier arrêté est en p. 36 en arabe et en p. 32 en français).
- **Rubriques du sommaire.** L'arabe dit « مراسيم تنظيمية » là où le français dit « DECRETS ».
- **Chiffres.** Le sommaire arabe écrit les numéros de page en chiffres arabes orientaux (٢٥, ٢٦…).
- **Titres.** Aucune différence de fond n'a été relevée entre les titres.

## Méthode

1. Le texte de chaque PDF a été extrait avec `pdftotext` (UTF-8), puis normalisé en NFKC pour convertir les formes de présentation arabes en lettres.
2. Une ligne a été créée par entrée du **sommaire** du numéro, avec la page indiquée dans le sommaire.
3. Chaque ligne a été vérifiée : le début du titre a été cherché dans le corps du PDF, et il est bien présent à la page indiquée pour les 87 lignes. Pour le règlement n° 26-04 de la Banque d'Algérie, le titre est écrit un peu autrement dans le corps (voir la colonne `remarque`), et il a été trouvé à la main en p. 33.
4. Les mentions de 90-11 ont été cherchées dans le texte intégral des trois PDF.
5. La date est la date grégorienne du texte (« الموافق … » ou « correspondant au … »), au format AAAA-MM-JJ.

## Limites (à vérifier par un humain)

- **Titres arabes.** Ils sont recopiés du sommaire, avec trois corrections dues à l'extraction : l'ordre des nombres (« 332-26 » corrigé en « 26-332 »), la place des virgules et des parenthèses, et la suppression des signes diacritiques (shadda, tanwin), que l'extraction place mal. Les lettres ne sont pas modifiées.
- **Labels et raisons.** Ils ont été proposés automatiquement ; les 14 cas douteux ont été tranchés par le relecteur humain (voir plus haut).
- **Décisions individuelles.** Chaque entrée du sommaire compte pour un texte, même si un décret de nomination désigne plusieurs personnes.
