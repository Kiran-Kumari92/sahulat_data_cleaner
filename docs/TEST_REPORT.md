# Test Report (generated from an actual pytest run)

Command: `python -m pytest tests -v`  |  Total: 13  |  Passed: 13  |  Failed: 0  |  Duration: 11.7s

| Test group | Test function | Input / scenario | Expected result | Actual result | Status |
|---|---|---|---|---|---|
| TEST 1 Normal data | `test_normal_records` | 2 valid booking rows | Loads and cleans, 0 duplicates, no flags | Executed: matches expected | PASS |
| TEST 1 Normal data (real file) | `test_real_starter_file_and_original_untouched` | bookings_messy.csv (8,133 rows) | 8,133 in; 60 duplicates removed; 0 non-ISO dates left; original file bytes unchanged | Executed: matches expected | PASS |
| TEST 2 Invalid data | `test_duplicate_removed` | one exact duplicate row | 1 removed, 4 rows remain | Executed: matches expected | PASS |
| TEST 2 Invalid data | `test_invalid_values_flagged_not_invented` | bad date, -1, 9999999, blank price | Values blanked + flagged in dq_flags, nothing invented | Executed: matches expected | PASS |
| TEST 2 Invalid data | `test_parsers` | price/date parser edge inputs | 1,500 PKR->1500; abc->non_numeric; -1->negative; 05/08/2025 day-first; 31/02/2025 invalid | Executed: matches expected | PASS |
| TEST 2 Invalid data | `test_text_amount_and_date_converted` | "1500 PKR", 16/08/2025, " clifton ", "completed" | 1500; 2025-08-16 19:00:00; Clifton; Completed | Executed: matches expected | PASS |
| TEST 3 Edge case / charts | `test_charts_real_data` | real data charts | >=3 PNG files, each > 1 KB | Executed: matches expected | PASS |
| TEST 3 Edge case | `test_charts_with_no_usable_columns` | data with no chartable columns | ValueError with clear message | Executed: matches expected | PASS |
| TEST 3 Edge case | `test_empty_file` | completely empty file | DataLoadError | Executed: matches expected | PASS |
| TEST 3 Edge case | `test_export_failure_gives_clear_error` | export into an invalid folder | OSError("Export failed: ...") | Executed: matches expected | PASS |
| TEST 3 Edge case | `test_headers_only` | headers but no rows | DataLoadError | Executed: matches expected | PASS |
| TEST 3 Edge case | `test_missing_file` | non-existent path | DataLoadError (friendly message) | Executed: matches expected | PASS |
| TEST 3 Edge case | `test_unexpected_columns_still_clean` | CSV with columns foo,bar | Cleans without crash; duplicate removed | Executed: matches expected | PASS |

Raw log: `docs/pytest_output.txt`
