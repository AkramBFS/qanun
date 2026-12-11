# Test Set v1 Report

Source: `data/questions/test_set_v1.csv` (50 questions).

## Language x Level

| Language | direct | combined | practical | dated | out_of_scope | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| fr | 14 | 6 | 4 | 8 | 13 | 45 |
| ar | 5 | 0 | 0 | 0 | 0 | 5 |
| Total | 19 | 6 | 4 | 8 | 13 | 50 |

## Level x Split

| Level | dev | heldout | Total |
| --- | ---: | ---: | ---: |
| direct | 11 | 8 | 19 |
| combined | 4 | 2 | 6 |
| practical | 2 | 2 | 4 |
| dated | 5 | 3 | 8 |
| out_of_scope | 8 | 5 | 13 |
| Total | 30 | 20 | 50 |

## Unresolved References

Questions with unresolved references are omitted from both JSON files:

| external_id | split | language | unresolved refs |
| --- | --- | --- | --- |
| Q015 | dev | fr | loi-90-11#26 |
| Q028 | dev | ar | loi-90-11#25 |

## Scorable Questions per Split

Criteria: French (`fr`), no `as_of_date`, `should_refuse` is false, all refs resolved.

- `dev`: 13
- `heldout`: 10
- Total scorable: 23

Held-out questions were not evaluated.
