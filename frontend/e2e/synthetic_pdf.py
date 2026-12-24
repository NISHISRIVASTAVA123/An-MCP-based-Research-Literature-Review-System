"""Generate a text-bearing synthetic PDF without using a real publication."""

import pymupdf

KNOWN_PASSAGE = "Results show an 18 percent reduction in calibration error in the Juniper cohort."


def synthetic_pdf_bytes() -> bytes:
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text(
            (60, 60),
            "\n".join([
                "Methods",
                "We evaluated a synthetic federated sepsis predictor in four simulated ICU sites.",
                "Hospitals used a fixed protocol with held-out time windows and identical endpoints.",
                "The validation sample included 480 synthetic admissions with controlled drift.",
                "Results",
                KNOWN_PASSAGE,
                "The model achieved an AUROC of 0.89 and a Brier score of 0.12 in held-out hospitals.",
                "The independent evaluation compared preplanned sensitivity groups with bootstrap intervals.",
                "Limitations",
                "The synthetic dataset cannot establish effectiveness in real clinical populations.",
                "Future work should compare clinically meaningful outcomes in prospective cohorts.",
            ]),
            fontsize=10,
        )
        return document.tobytes(no_new_id=True)


if __name__ == "__main__":
    from pathlib import Path
    import sys

    Path(sys.argv[1]).write_bytes(synthetic_pdf_bytes())
