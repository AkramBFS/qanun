# Provenance Check of Local PDFs

Hash comparison on 2026-11-25 against the official URL; a match proves the local file is byte-identical to what joradp.dz served that day, nothing more.

| local file | official URL | local sha256[:12] | official sha256[:12] | match |
| --- | --- | --- | --- | --- |
| A1990001.pdf | https://www.joradp.dz/FTP/jo-arabe/1990/A1990001.pdf | `fcc957bd48ff` | `fcc957bd48ff` | yes |
| A1990017.pdf | https://www.joradp.dz/FTP/jo-arabe/1990/A1990017.pdf | `9999c31323eb` | `9999c31323eb` | yes |
| A1990057.pdf | https://www.joradp.dz/FTP/jo-arabe/1990/A1990057.pdf | `52a7ad574195` | `52a7ad574195` | yes |
| A1991068.pdf | https://www.joradp.dz/FTP/jo-arabe/1991/A1991068.pdf | `f9d1dc6a42e8` | `f9d1dc6a42e8` | yes |
| A1994020.pdf | https://www.joradp.dz/FTP/jo-arabe/1994/A1994020.pdf | `e23aa4bf4e79` | `e23aa4bf4e79` | yes |
| A1996043.pdf | https://www.joradp.dz/FTP/jo-arabe/1996/A1996043.pdf | `e9d833d0ce72` | `e9d833d0ce72` | yes |
| A1997003.pdf | https://www.joradp.dz/FTP/jo-arabe/1997/A1997003.pdf | `0dd3def7864e` | `0dd3def7864e` | yes |
| A2026077.pdf | https://www.joradp.dz/FTP/jo-arabe/2026/A2026077.pdf | `fb3d27070e42` | `fb3d27070e42` | yes |
| A2026078.pdf | https://www.joradp.dz/FTP/jo-arabe/2026/A2026078.pdf | `c8d34fbc22d4` | `c8d34fbc22d4` | yes |
| AConsti.pdf | https://www.joradp.dz/FTP/jo-arabe/2020/A2020082.pdf | `6b4914ae40e3` | `778ba537b311` | no |
| F1990017.pdf | https://www.joradp.dz/FTP/jo-francais/1990/F1990017.pdf | `b7c60b8cee3d` | `b7c60b8cee3d` | yes |
| F1991020.pdf | https://www.joradp.dz/FTP/jo-francais/1991/F1991020.pdf | `9bf7ef867cc4` | `9bf7ef867cc4` | yes |
| F1994043.pdf | https://www.joradp.dz/FTP/jo-francais/1994/F1994043.pdf | `bc32d46bd6bc` | `bc32d46bd6bc` | yes |
| F1996043.pdf | https://www.joradp.dz/FTP/jo-francais/1996/F1996043.pdf | `4bacbe5021c5` | `4bacbe5021c5` | yes |
| F1997003.pdf | https://www.joradp.dz/FTP/jo-francais/1997/F1997003.pdf | `8fe254d8c46e` | `8fe254d8c46e` | yes |
| F2026078.pdf | https://www.joradp.dz/FTP/jo-francais/2026/F2026078.pdf | `1705187acd85` | `1705187acd85` | yes |
| FConsti.pdf | https://www.joradp.dz/FTP/jo-francais/2020/F2020082.pdf | `5135a33b772e` | `8c4254ec4bbe` | no |

Note: `F1991068.pdf` and `F1994020.pdf` were collected directly from `joradp.dz` (see `docs/results/collect_first_run.log` and `data/raw/SOURCES.md`); `loi90-11_1990.pdf` has no official single-issue counterpart and was skipped.
