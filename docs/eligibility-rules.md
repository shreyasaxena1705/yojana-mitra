# Eligibility rules

Rules are JSON data (never code), validated by `eligibility/validators.py` before saving.

```json
{"logic": "AND", "conditions": [
  {"id": "age_min", "field": "age_years", "operator": "GTE", "value": 18, "source_ref": "docver:p4"},
  {"id": "work", "logic": "OR", "conditions": [
    {"field": "occupation_code", "operator": "EQ", "value": "FARMER"},
    {"field": "occupation_code", "operator": "EQ", "value": "AGRICULTURAL_WORKER"}]},
  {"id": "land", "field": "landholding_band", "operator": "EXISTS", "value": true,
   "applies_if": {"field": "occupation_code", "operator": "EQ", "value": "FARMER"}}
]}
```

**Fields:** `age_years` (from date of birth), `annual_family_income` (exact, or the income band as a range),
`state_code`, `district_code`, `location_type`, `occupation_code`, `education_level`, `social_category`,
`disability_status`, `gender`, `landholding_band`, `farmer_type`. Code values must exist in `core/vocab.py`.

**Operators:** EQ, NEQ, GT, GTE, LT, LTE, IN, NOT_IN, BETWEEN (inclusive), EXISTS (`true` only).
Groups: `logic` AND/OR, max depth 4. `mandatory: false` = reported, never decisive. `applies_if` gives NOT_APPLICABLE.

**Decision:** mandatory FAIL → NOT_ELIGIBLE; else mandatory UNKNOWN → MORE_INFORMATION_REQUIRED; else
POTENTIALLY_ELIGIBLE. Missing data is UNKNOWN, never 0/false.

**Income bands:** lower bound inclusive, upper exclusive. If a limit falls inside the user's band the result is
UNKNOWN and the user is asked for the exact amount.

**State scope:** a scheme limited to certain states automatically gets a labelled `scheme_state_scope` condition.
