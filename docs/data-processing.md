# Data Processing

## Ingestion & Parsing

- **CSV**: Reads UTF-8 / UTF-8 BOM (falling back to Latin-1), auto-detects common delimiters (`,`, `;`, `\t`, `|`), handles quoted values, skips completely empty rows, and deduplicates empty or repeated column headers.
- **XLSX**: Uses OpenPyXL to list sheet names, preview individual sheets, detect empty sheets without crashing, and import the user-selected sheet.
- **Validation**: Enforces `MAX_UPLOAD_MB` and `MAX_DATASET_ROWS` and stores uploads under generated UUID filenames to prevent path traversal.

## Type Inference

Each column is inferred as one of: `integer`, `float`, `boolean`, `date`, `datetime`, `categorical`, `text`, or `unknown`. String columns are classified as `categorical` when cardinality is `<= 50`, unique ratio `<= 0.5`, and average length `<= 64`.

## Filtering & Aggregations

All views share AND-combined `FilterCondition` rules:
- Text/categorical: `equals`, `not_equals`, `contains`, `not_contains`, `is_empty`, `is_not_empty`
- Numeric: `equals`, `not_equals`, `gt`, `lt`, `gte`, `lte`, `between`, `is_empty`, `is_not_empty`
- Date: `on`, `before`, `after`, `is_empty`, `is_not_empty`
- Boolean: `is_true`, `is_false`, `is_empty`

Supported aggregations: `count`, `sum`, `avg`, `min`, `max`, `median`, `distinct_count`. `sum`, `avg`, and `median` are strictly restricted to numeric columns.

## Profiling & Outliers

- Dataset summary: row/column counts, dtype breakdown, missing cell count/percentage, duplicate rows, memory usage, and a composite quality score.
- Numeric stats: min, Q1, median, mean, Q3, max, IQR, standard deviation, zero/negative counts, histogram, and outliers using `Q1 - 1.5 * IQR` / `Q3 + 1.5 * IQR` (outliers are flagged, never automatically deleted).
- Correlation matrix: Pearson correlation across non-constant numeric columns with explicit notice that correlation does not imply causation.

## Cleaning & Versioning

- Preview runs on a copy of the active DataFrame and never mutates stored files.
- Apply writes a new `v<n>.csv` snapshot, inserts a `DatasetVersion` + `CleaningOperation` audit record, updates the active version pointer, and invalidates cached profiles and insights.
- Original imported files (`originals/`) and `v1.csv` remain immutable. Users can undo the last operation, restore any version, or reset to `v1`.

## Safe Exports

CSV exports neutralize cells starting with `=`, `+`, `-`, `@`, `\t`, or `\r` by prefixing a single quote (`'`) to mitigate spreadsheet formula injection.
