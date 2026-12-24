# Skill tag check: 50 job descriptions

How often are the model's skill tags right, and how often does it miss a skill?

## Files

| File | What it is |
|---|---|
| `writeup.pdf` | The one-page write-up: the check, the numbers, three failure patterns, one fix |
| `labels.csv` | One row per description: required skills, nice-to-have skills, tags judged right, right but wrongly named, wrong, and missing |
| `tag_level.csv` | One row per tag or missed skill, with the verdict and the reason |
| `check.py` | The script that applies the check and prints every number in the write-up |
| `data/` | The two input files, unchanged |

## Run it

```
python3 check.py
```

Python 3, standard library only. It rewrites `labels.csv` and `tag_level.csv` and prints the counts.

## Headline numbers

- Right skill: 172 of 200 tags (86.0%). Right and named exactly as on the list: 154 of 200 (77.0%).
- Wrong tags: 28 of 200 (14.0%).
- Required skills missed: 25 of 177 (14.1%).
- Descriptions with nothing to fix: 9 of 50.
- After the proposed list filter (run in `check.py`): 172 of 184 tags right by exact name (93.5%).

## Tools used

- Python 3 for the counting.
