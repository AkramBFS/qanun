"""Console demo for Feature F3.4: word diff of two FAKE wordings."""

from app.f3_versions.word_diff import compute_word_diff


def main() -> int:
    """Print a FAKE redline: [-deleted-] and {+inserted+}."""
    old = "Le salarié fictif reçoit trois jetons par mois."
    new = "Le salarié fictif reçoit cinq jetons bleus par semaine."
    segments, inserted, deleted = compute_word_diff(old, new)
    marks = {"equal": "{}", "delete": "[-{}-] ", "insert": "{{+{}+}} "}
    print(
        "".join(
            marks[segment.op].format(
                segment.text.strip() if segment.op != "equal" else segment.text
            )
            for segment in segments
        )
    )
    print(f"{inserted} word(s) inserted, {deleted} word(s) deleted")
    print("F3.4 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
