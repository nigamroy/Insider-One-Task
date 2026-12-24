"""
Checks the model's skill tags against what each job description asks for.

Run:  python3 check.py
Reads data/job-descriptions-tagged.csv and data/skill-list.csv
Writes labels.csv (one row per description), tag_level.csv (one row per tag
or missed skill) and prints the numbers used in the write-up.
"""
import csv
import re
from collections import Counter, defaultdict

JD_FILE = "data/job-descriptions-tagged.csv"
SKILL_FILE = "data/skill-list.csv"

# Tags that mean a listed skill but are not written the way the list writes it.
# Built by reading every tag that failed an exact match against the list.
SYNONYMS = {
    "Node": "Node.js",
    "Excel": "Microsoft Excel",
    "JS": "JavaScript",
    "ML": "Machine Learning",
    "Postgres": "PostgreSQL",
    "API": "REST APIs",
    "Financial Modeling": "Financial Modelling",
    "Social Media": "Social Media Marketing",
}

# The descriptions use a handful of sentence shapes. Each one tells us
# whether the skills in it are needed or only nice to have.
REQUIRED_PATTERNS = [
    r"We need someone who knows (.+?)\.(?= |$)",
    r"You will use (.+?) every day\.",
    r"You must be comfortable with (.+?)\.(?= |$)",
    r"Required: (.+?)\.(?= |$)",
]
OPTIONAL_PATTERNS = [
    r"\. ([^.]+?) is a plus, not a must\.",
    r"Nice to have: (.+?)\.(?= |$)",
    r"Bonus if you have used (.+?)\.(?= |$)",
]


def split_skills(text):
    """'Python, Statistics and Microsoft Excel' -> ['Python', 'Statistics', 'Microsoft Excel']"""
    parts = re.split(r",\s*|\s+and\s+", text)
    return [p.strip() for p in parts if p.strip()]


def find_skills(description, patterns):
    found = []
    for pat in patterns:
        for m in re.finditer(pat, description):
            found.extend(split_skills(m.group(1)))
    return found


def main():
    with open(SKILL_FILE, newline="") as f:
        skills = [r["skill"] for r in csv.DictReader(f)]
    skill_set = set(skills)

    with open(JD_FILE, newline="") as f:
        jds = list(csv.DictReader(f))

    label_rows = []
    tag_rows = []
    totals = Counter()
    wrong_kinds = Counter()
    name_variants = Counter()

    for jd in jds:
        desc = jd["description"]
        required = find_skills(desc, REQUIRED_PATTERNS)
        optional = find_skills(desc, OPTIONAL_PATTERNS)

        # Safety checks on the reading of the description itself.
        for s in required + optional:
            assert s in skill_set, f"{jd['jd_id']}: '{s}' is not on the skill list"
        assert required, f"{jd['jd_id']}: no required skills found"
        assert not set(required) & set(optional), jd["jd_id"]
        # Any listed skill that appears in the text must have been picked up.
        for s in skills:
            if re.search(r"(?<![\w.])" + re.escape(s) + r"(?![\w+])", desc):
                if s == "Research" and "User Research" in desc and "Research" not in required + optional:
                    continue  # 'Research' only appears inside 'User Research'
                assert s in required + optional, f"{jd['jd_id']}: '{s}' in text but not parsed"

        tags = [t.strip() for t in jd["model_tags"].split(";") if t.strip()]
        asked = set(required) | set(optional)

        right, right_bad_name, wrong = [], [], []
        covered = set()
        for tag in tags:
            canonical = tag if tag in skill_set else SYNONYMS.get(tag)
            if canonical in asked:
                covered.add(canonical)
                level = "required" if canonical in required else "nice to have"
                if tag == canonical:
                    right.append(tag)
                    verdict = "right"
                else:
                    right_bad_name.append(f"{tag} -> {canonical}")
                    name_variants[tag] += 1
                    verdict = "right skill, wrong name"
                tag_rows.append([jd["jd_id"], tag, canonical, level, verdict, ""])
            else:
                if canonical is None:
                    kind = "not on the skill list"
                else:
                    kind = "on the list but not in the description"
                wrong.append(tag)
                wrong_kinds[kind] += 1
                tag_rows.append([jd["jd_id"], tag, canonical or "", "", "wrong", kind])

        missed_req = [s for s in required if s not in covered]
        missed_opt = [s for s in optional if s not in covered]
        for s in missed_req:
            tag_rows.append([jd["jd_id"], "", s, "required", "missed", ""])
        for s in missed_opt:
            tag_rows.append([jd["jd_id"], "", s, "nice to have", "missed (nice to have)", ""])

        # The proposed fix, applied to the tags we already have: keep list
        # names, rename known aliases, drop everything else.
        fixed = []
        for tag in tags:
            name = tag if tag in skill_set else SYNONYMS.get(tag)
            if name and name not in fixed:
                fixed.append(name)
        totals["fixed_tags"] += len(fixed)
        totals["fixed_right"] += sum(1 for s in fixed if s in asked)
        totals["fixed_found_required"] += sum(1 for s in required if s in fixed)

        totals["tags"] += len(tags)
        totals["right"] += len(right)
        totals["right_bad_name"] += len(right_bad_name)
        totals["wrong"] += len(wrong)
        totals["required"] += len(required)
        totals["missed_required"] += len(missed_req)
        totals["optional"] += len(optional)
        totals["missed_optional"] += len(missed_opt)
        totals["jd_any_wrong"] += bool(wrong)
        totals["jd_any_missed_req"] += bool(missed_req)
        totals["jd_clean"] += not wrong and not missed_req and not right_bad_name

        label_rows.append({
            "jd_id": jd["jd_id"],
            "title": jd["title"],
            "required_skills": "; ".join(required),
            "nice_to_have_skills": "; ".join(optional),
            "model_tags": "; ".join(tags),
            "tags_right": "; ".join(right),
            "tags_right_skill_wrong_name": "; ".join(right_bad_name),
            "tags_wrong": "; ".join(wrong),
            "missing_required": "; ".join(missed_req),
            "missing_nice_to_have": "; ".join(missed_opt),
        })

    with open("labels.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(label_rows[0].keys()))
        w.writeheader()
        w.writerows(label_rows)

    with open("tag_level.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["jd_id", "model_tag", "list_skill", "level_in_description", "verdict", "why_wrong"])
        w.writerows(tag_rows)

    t = totals
    ok_meaning = t["right"] + t["right_bad_name"]

    def pct(a, b):
        return f"{a}/{b} = {100 * a / b:.1f}%"

    print("Descriptions:", len(jds))
    print("Tags given by the model:", t["tags"])
    print("  right skill (any spelling):     ", pct(ok_meaning, t["tags"]))
    print("  right skill, exact list name:   ", pct(t["right"], t["tags"]))
    print("  right skill, wrong name:        ", t["right_bad_name"], dict(name_variants))
    print("  wrong:                          ", pct(t["wrong"], t["tags"]), dict(wrong_kinds))
    print("Required skills in descriptions:", t["required"])
    print("  missed:                         ", pct(t["missed_required"], t["required"]))
    print("  found:                          ", pct(t["required"] - t["missed_required"], t["required"]))
    print("Nice-to-have skills:", t["optional"])
    print("  not tagged:                     ", pct(t["missed_optional"], t["optional"]))
    print("Descriptions with at least one wrong tag:   ", pct(t["jd_any_wrong"], len(jds)))
    print("Descriptions with at least one missed must: ", pct(t["jd_any_missed_req"], len(jds)))
    print("Descriptions with nothing to fix:           ", pct(t["jd_clean"], len(jds)))

    def wilson(a, b, z=1.96):
        """95% range for a rate measured as a out of b."""
        p = a / b
        mid = (p + z * z / (2 * b)) / (1 + z * z / b)
        half = z * ((p * (1 - p) / b + z * z / (4 * b * b)) ** 0.5) / (1 + z * z / b)
        return f"{100 * (mid - half):.1f}% to {100 * (mid + half):.1f}%"

    print("\n95% ranges (the sample is small)")
    print("  right skill:            ", wilson(ok_meaning, t["tags"]))
    print("  right, exact list name: ", wilson(t["right"], t["tags"]))
    print("  required skills missed: ", wilson(t["missed_required"], t["required"]))

    print("\nSame data under other rules")
    tags_on_required = t["required"] - t["missed_required"]
    print("  nice-to-have tags counted as wrong -> right tags:",
          pct(tags_on_required, t["tags"]))
    all_asked = t["required"] + t["optional"]
    print("  untagged nice-to-haves counted as misses -> missed:",
          pct(t["missed_required"] + t["missed_optional"], all_asked))

    print("\nAfter the list filter (aliases renamed, off-list tags dropped)")
    print("  tags left:              ", t["fixed_tags"])
    print("  right, exact list name: ", pct(t["fixed_right"], t["fixed_tags"]))
    print("  wrong:                  ", pct(t["fixed_tags"] - t["fixed_right"], t["fixed_tags"]))
    print("  required skills found:  ", pct(t["fixed_found_required"], t["required"]))
    print()

    wrong_tags = Counter(r[1] for r in tag_rows if r[4] == "wrong")
    print("Wrong tags by name:", dict(wrong_tags.most_common()))
    missed = Counter(r[2] for r in tag_rows if r[4] == "missed")
    print("Missed required by skill:", dict(missed.most_common()))
    by_jd = defaultdict(list)
    for r in tag_rows:
        if r[4] in ("wrong", "missed", "right skill, wrong name"):
            by_jd[r[0]].append((r[4], r[1] or r[2]))
    for k in sorted(by_jd):
        print(k, by_jd[k])


if __name__ == "__main__":
    main()
