# Test Set v1 Report

Source: `data/questions/test_set_v1.csv` (60 questions).

## Language x Level

| Language | direct | combined | practical | dated | out_of_scope | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| fr | 14 | 6 | 4 | 8 | 17 | 49 |
| ar | 5 | 0 | 0 | 0 | 6 | 11 |
| Total | 19 | 6 | 4 | 8 | 23 | 60 |

## Level x Split

| Level | dev | heldout | Total |
| --- | ---: | ---: | ---: |
| direct | 11 | 8 | 19 |
| combined | 4 | 2 | 6 |
| practical | 2 | 2 | 4 |
| dated | 5 | 3 | 8 |
| out_of_scope | 14 | 9 | 23 |
| Total | 36 | 24 | 60 |

## Unresolved References

None (all expected article references resolved).

## Scorable Questions per Split

Criteria: French (`fr`), no `as_of_date`, `should_refuse` is false, all refs resolved.

- `dev`: 14
- `heldout`: 10
- Total scorable: 24

Held-out questions were not evaluated.
