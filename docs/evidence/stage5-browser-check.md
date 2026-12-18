# Stage 5 browser check

Date: 2026-12-18

## Test setup

- Started the application using the project README on isolated local ports.
- Created a fresh PostgreSQL test database, applied migrations, and confirmed the initial manual view showed zero records without an application error.
- Dropped the isolated test database and stopped the temporary services after verification. The existing application database was left untouched.

## Manual shift

Entered one manual shift for 2026-12-18: Test Bottle Line, Day, 500 mL PET Bottle; 60 planned minutes; 10 minutes downtime for Equipment fault; 30 second ideal cycle; 100 total units; 80 good units.

| Measure | Observed |
| --- | ---: |
| Run time | 50 min |
| Rejects | 20 |
| Availability | 83.33% |
| Performance | 100% |
| Quality | 80% |
| OEE | 66.67% |
| Equipment fault | 10 min |
| Manual records | 1 |

## Error, filter, export, and sample checks

- Good units set to 101 for 100 total were rejected with “Good units cannot exceed total units.” No record was added.
- Resubmitting the original identifiers returned the duplicate-record error. Totals and record count remained unchanged.
- Line and product filters selected the entered shift and preserved its metrics.
- Downloaded CSV was checked: it contains one data row, all manual, with 100 total, 80 good, 20 rejects, 60 planned minutes, 10 downtime minutes, 30 second ideal cycle, and 83.33% / 100% / 80% / 66.67% availability / performance / quality / OEE.
- Loaded 84 clearly labeled synthetic sample shifts. Switching back to manual-only showed one shift and 66.67% OEE. The manual-only CSV has no sample rows.

## Evidence and implementation checks

- CSV: `industrialai-production-entered-2026-12-01-to-2026-12-18.csv` in this folder.
- Frontend production build completed successfully; backend Python compilation completed successfully.
- The browser screenshot was visible during the check, but could not be written to a PNG in this environment: macOS `screencapture` returned “could not create image from display,” and the browser screenshot API did not provide a file-save path.
