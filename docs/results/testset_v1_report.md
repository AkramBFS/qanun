# Test Set v1 Report

Source: `data/questions/test_set_v1.csv` (30 questions).

## Language x Level

| Language | direct | combined | practical | dated | out_of_scope | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| fr | 10 | 5 | 3 | 4 | 3 | 25 |
| ar | 5 | 0 | 0 | 0 | 0 | 5 |
| Total | 15 | 5 | 3 | 4 | 3 | 30 |

## Level x Split

| Level | dev | heldout | Total |
| --- | ---: | ---: | ---: |
| direct | 9 | 6 | 15 |
| combined | 3 | 2 | 5 |
| practical | 2 | 1 | 3 |
| dated | 2 | 2 | 4 |
| out_of_scope | 2 | 1 | 3 |
| Total | 18 | 12 | 30 |

## Unresolved References

Questions with unresolved references are omitted from both JSON files:

| external_id | split | language | unresolved refs |
| --- | --- | --- | --- |
| Q026 | dev | ar | constitution-2020-ar#66 |
| Q027 | heldout | ar | constitution-2020-ar#69 |
| Q028 | dev | ar | constitution-2020-ar#70 |
| Q029 | heldout | ar | constitution-2020-ar#68 |
| Q030 | dev | ar | constitution-2020-ar#66 |

## Scorable Questions per Split

Criteria: French (`fr`), no `as_of_date`, `should_refuse` is false, all refs resolved.

- `dev`: 11
- `heldout`: 7
- Total scorable: 18

Held-out questions were not evaluated.
