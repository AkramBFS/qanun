# Verification manuelle de 30 relations juridiques (F4.5 / F7.4)

Ce tableau regroupe 30 relations candidates extraites exclusivement de fichiers du depot :
- Lignes 1 a 15 : visas du preambule de `data/ocr_reference/A1990017_p002.txt` (lignes 6 a 50, `feature/f4-5-graph`).
- Lignes 16 a 22 : les 7 relations validees de `docs/results/graph_triples_review.md` (PR #61).
- Lignes 23 a 30 : les 8 premieres operations listees dans `docs/results/amendments_1991_1997.md` (PR #59).

> **Note methodologique** : Les colonnes `auto_sentence_found` et `auto_object_number_in_sentence` sont des controles mecaniques (correspondance textuelle et presence des groupes de chiffres), jamais un jugement juridique. Les colonnes `correcte` et `remarque` sont laissees vides pour etre remplies a la main par l'etudiant apres lecture de chaque phrase source.

| n | subject | predicate | object | source_sentence | source_path_line | auto_sentence_found | auto_object_number_in_sentence | correcte | remarque |
| ---: | :--- | :--- | :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| 1 | `loi-90-11` | `cites` | `ref-ar-52-53-54-113-115-117` | - بناء على الدستور، لاسيما المواد 52 و53 و54 و113 و115 و117 منه، | `data/ocr_reference/A1990017_p002.txt:line 6-7` | yes | yes |  |  |
| 2 | `loi-90-11` | `cites` | `ref-ar-66-156` | - وبمقتضى الأمر رقم 66 - 156 المؤرخ في 18 صفر عام 1386 الموافق 8 يونيو سنة 1966، المعدل والمتمم، المتضمن قانون العقوبات، | `data/ocr_reference/A1990017_p002.txt:line 8-10` | yes | yes |  |  |
| 3 | `loi-90-11` | `cites` | `ref-ar-71-74` | - وبمقتضى الأمر رقم 71 - 74 المؤرخ في 28 رمضان عام 1391 الموافق 16 نوفمبر سنة 1971، المتعلق بالتسيير الاشتراكي للمؤسسات، | `data/ocr_reference/A1990017_p002.txt:line 11-13` | yes | yes |  |  |
| 4 | `loi-90-11` | `cites` | `ref-ar-75-31` | - وبمقتضى الأمر رقم 75 - 31 المؤرخ في 17 ربيع الثاني عام 1395 الموافق 29 أبريل سنة 1975، المتعلق بالشروط العامة للعمل في القطاع الخاص، | `data/ocr_reference/A1990017_p002.txt:line 14-16` | yes | yes |  |  |
| 5 | `loi-90-11` | `cites` | `ref-ar-78-12` | - وبمقتضى القانون رقم 78 - 12 المؤرخ في أول رمضان عام 1398 الموافق 5 غشت سنة 1978، المتضمن القانون الأساسي العام للعامل، | `data/ocr_reference/A1990017_p002.txt:line 17-19` | yes | yes |  |  |
| 6 | `loi-90-11` | `cites` | `ref-ar-81-03` | - وبمقتضى القانون رقم 81 - 03 المؤرخ في 16 ربيع الثاني عام 1401 الموافق 21 فبراير سنة 1981، الذي يحدد المدة القانونية للعمل، | `data/ocr_reference/A1990017_p002.txt:line 20-22` | yes | yes |  |  |
| 7 | `loi-90-11` | `cites` | `ref-ar-81-08` | - وبمقتضى القانون رقم 81 - 08 المؤرخ في 24 شعبان عام 1401 الموافق 27 يونيو سنة 1981، المتعلق بالعطل السنوية، | `data/ocr_reference/A1990017_p002.txt:line 23-25` | yes | yes |  |  |
| 8 | `loi-90-11` | `cites` | `ref-ar-82-06` | - وبمقتضى القانون رقم 82 - 06 المؤرخ في 3 جمادى الأولى عام 1402 الموافق 27 فبراير سنة 1982، المتعلق بعلاقات العمل الفردية، | `data/ocr_reference/A1990017_p002.txt:line 26-28` | yes | yes |  |  |
| 9 | `loi-90-11` | `cites` | `ref-ar-88-01` | - وبمقتضى القانون رقم 88 - 01 المؤرخ في 22 جمادى الأولى عام 1408 الموافق 12 يناير سنة 1988، المتضمن القانون التوجيهي للمؤسسات العمومية الاقتصادية، | `data/ocr_reference/A1990017_p002.txt:line 29-31` | yes | yes |  |  |
| 10 | `loi-90-11` | `cites` | `ref-ar-88-02` | - وبمقتضى القانون رقم 88 - 02 المؤرخ في 22 جمادى الاولى عام 1408 الموافق 12 يناير سنة 1988، المتعلق بالتخطيط، | `data/ocr_reference/A1990017_p002.txt:line 32-33` | yes | yes |  |  |
| 11 | `loi-90-11` | `cites` | `ref-ar-88-04` | - وبمقتضى القانون رقم 88 - 04 المؤرخ في 22 جمادى الأولى عام 1408 الموافق 12 يناير سنة 1988، المعدل والمتمم للأمر رقم 75 - 59 المؤرخ في 26 سبتمبر سنة 1975، المتضمن القانون التجاري، والذي يحدد القواعد الخاصة المطبقة على المؤسسات العمومية الاقتصادية، | `data/ocr_reference/A1990017_p002.txt:line 34-38` | yes | yes |  |  |
| 12 | `loi-90-11` | `cites` | `ref-ar-88-06` | - وبمقتضى القانون رقم 88 - 06 المؤرخ في 22 جمادى الاولى عام 1408 الموافق 12 يناير سنة 1988، المتعلق بنظام البنوك والقرض، | `data/ocr_reference/A1990017_p002.txt:line 39-41` | yes | yes |  |  |
| 13 | `loi-90-11` | `cites` | `ref-ar-90-02` | - وبمقتضى القانون رقم 90 - 02 المؤرخ في 10 رجب عام 1410 الموافق 6 فبراير سنة 1990، المتعلق بالوقاية من النزاعات الجماعية للعمل وتسويتها وممارسة حق الاضراب، | `data/ocr_reference/A1990017_p002.txt:line 42-44` | yes | yes |  |  |
| 14 | `loi-90-11` | `cites` | `ref-ar-90-03` | - وبمقتضى القانون رقم 90 - 03 المؤرخ في 10 رجب عام 1410 الموافق 6 فبراير سنة 1990، المتعلق بمفتشية العمل، | `data/ocr_reference/A1990017_p002.txt:line 45-47` | yes | yes |  |  |
| 15 | `loi-90-11` | `cites` | `ref-ar-90-04` | - وبمقتضى القانون رقم 90 - 04 المؤرخ في 10 رجب عام 1410 الموافق 6 فبراير سنة 1990، المتعلق بالنزاعات الفردية للعمل، | `data/ocr_reference/A1990017_p002.txt:line 48-50` | yes | yes |  |  |
| 16 | `loi-91-29` | `modifies` | `loi-90-11#73` | Art. 2. — L'article 73 de la loi n° 90-11 du 21 avril 1990 susvisée est modifié comme suit : | `data/amending_texts/loi-91-29.txt:line 68-70` | yes | yes |  |  |
| 17 | `loi-91-29` | `completes` | `loi-90-11#73` | Art. 3. — L'article 73 de la loi n° 90-11 du 21 avril 1990 susvisée est complétée par les articles 73-1, 73-2, 73-3, 73-4, 73-5, 73-6 suivants : | `data/amending_texts/loi-91-29.txt:line 116-119` | yes | yes |  |  |
| 18 | `decret-legislatif-94-03` | `completes` | `loi-90-11` | Article. 1er. — Les dispositions de la loi n° 90-11 du 21 avril 1990 susvisée sont complétées par un article 87 bis ainsi conçu : | `data/raw/F1994020.pdf (p.5 (JO p. 5); docs/results/graph_triples_review.md:line 13)` | no | yes |  |  |
| 19 | `ordonnance-96-21` | `completes` | `loi-90-11#12` | Art. 2. — L'article 12 de la loi n° 90-11 du 21 avril 1990 susvisée, est complété par un 5ème paragraphe rédigé comme suit : | `data/raw/F1996043.pdf (p.6 (JO p. 6); docs/results/graph_triples_review.md:line 14)` | no | yes |  |  |
| 20 | `ordonnance-96-21` | `modifies` | `loi-90-11#42` | Art. 6. — L'article 42 de la loi n° 90-11 du 21 avril 1990 susvisée est modifié et rédigé comme suit : | `data/raw/F1996043.pdf (p.6 (JO p. 6); docs/results/graph_triples_review.md:line 15)` | no | yes |  |  |
| 21 | `ordonnance-97-02` | `completes` | `loi-90-11` | Art. 2. — Il est inséré dans la loi n° 90-11 du 21 avril 1990 un article 52 bis, rédigé comme suit: | `data/amending_texts/ordonnance-97-02.txt:line 59-61` | yes | yes |  |  |
| 22 | `ordonnance-97-03` | `cites` | `loi-90-11` | Vu la loi n° 90-11 du 21 avril 1990, modifiée et complétée, relative aux relations de travail et notamment ses articles 22 à 26 et 157, alinéa 2 ; | `data/amending_texts/ordonnance-97-03.txt:line 29-32` | yes | yes |  |  |
| 23 | `loi-91-29` | `modify` | `loi-90-11#73` | \| loi-91-29 \| modify \| 73 \| 1.0 \| differs \| 0.842 \| | `docs/results/amendments_1991_1997.md:line 43` | yes | no |  |  |
| 24 | `loi-91-29` | `insert` | `loi-90-11#73-1` | \| loi-91-29 \| insert \| 73-1 \| 1.0 \| differs \| 0.876 \| | `docs/results/amendments_1991_1997.md:line 44` | yes | no |  |  |
| 25 | `loi-91-29` | `insert` | `loi-90-11#73-2` | \| loi-91-29 \| insert \| 73-2 \| 0.3 \| no wording \| - \| | `docs/results/amendments_1991_1997.md:line 45` | yes | no |  |  |
| 26 | `loi-91-29` | `insert` | `loi-90-11#73-3` | \| loi-91-29 \| insert \| 73-3 \| 0.3 \| no wording \| - \| | `docs/results/amendments_1991_1997.md:line 46` | yes | no |  |  |
| 27 | `loi-91-29` | `insert` | `loi-90-11#73-4` | \| loi-91-29 \| insert \| 73-4 \| 0.3 \| no wording \| - \| | `docs/results/amendments_1991_1997.md:line 47` | yes | no |  |  |
| 28 | `loi-91-29` | `insert` | `loi-90-11#73-5` | \| loi-91-29 \| insert \| 73-5 \| 0.3 \| no wording \| - \| | `docs/results/amendments_1991_1997.md:line 48` | yes | no |  |  |
| 29 | `loi-91-29` | `insert` | `loi-90-11#73-6` | \| loi-91-29 \| insert \| 73-6 \| 0.3 \| no wording \| - \| | `docs/results/amendments_1991_1997.md:line 49` | yes | no |  |  |
| 30 | `decret-legislatif-94-03` | `insert` | `loi-90-11#87 bis` | \| decret-legislatif-94-03 \| insert \| 87 bis \| 1.0 \| matches \| 0.973 \| | `docs/results/amendments_1991_1997.md:line 50` | yes | no |  |  |

Résultat : ___ relations correctes sur ___, taux = ___
