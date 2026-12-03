# browser-error-log Specification

## Purpose

Records errors that happen in the participant's browser page in the same local diagnostic log as the app's own errors, safely and with limits.

## Requirements

### Requirement: Browser errors are written to the diagnostic log
When the page hits an error or an unhandled rejection, it SHALL send a short report to the app, which SHALL write it to the diagnostic log marked as coming from the browser. The page SHALL look and behave exactly as before.

#### Scenario: Page error
- **WHEN** the page raises an unhandled error
- **THEN** the log has a record marked as from the browser with the error type, a redacted message and the page area, and the participant sees the same message as before

### Requirement: Intake needs the access token
The intake SHALL accept a report only with the app's access token; otherwise it SHALL refuse it and write nothing.

#### Scenario: Missing token
- **WHEN** a request without the token posts a report
- **THEN** it is refused and the log is unchanged

### Requirement: Intake is size-limited and rate-limited
The intake SHALL refuse reports larger than a fixed small size, SHALL accept only a fixed set of fields, and SHALL drop reports beyond a fixed rate, so the page cannot fill the log.

#### Scenario: Oversized report
- **WHEN** a report exceeds the size limit
- **THEN** it is refused and nothing is written

#### Scenario: Error storm
- **WHEN** the page sends a long burst of errors
- **THEN** only the allowed number per interval is written and one record notes that others were dropped

### Requirement: Browser text is treated as untrusted
Browser report text SHALL pass the same redaction and control-character handling as every other record, and SHALL NOT include page content typed or shown to the participant.

#### Scenario: Injection attempt
- **WHEN** a report contains a newline and text shaped like a log record
- **THEN** the log still has exactly one line for it
