# Dataset structure

All documents are supplied locally. The project does not automatically download datasets.

- `scanned/`, `printed/`, `handwritten/`, `tables/`, `low_quality/`: document categories.
- `english/`, `tamil/`: language-oriented collections.
- `evaluation/`: held-out evaluation documents; ground truth goes in `evaluation/ground_truth/` with matching base filenames.
- `training/`: reserved for future training material and kept separate from evaluation data.

Check the license and redistribution terms for each dataset before adding it. Do not commit private or sensitive documents.
