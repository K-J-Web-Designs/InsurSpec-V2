---
description: "Generate golden-master characterization tests to lock down current legacy behavior before refactoring."
---

# Characterization Tests (Golden Master)

## Goal
Capture the observable inputs, outputs, and side effects of legacy code *as it behaves today* before making any structural edits.

## Steps
1. Inspect the target module's public entry points, external I/O boundaries, and existing tests.
2. Author deterministic characterization tests covering the **Essential Test Triad**:
   - **Happy Path**: Representative production-like inputs and verified outputs.
   - **Key Boundary**: Edge cases, empty/null inputs, date/numeric precision boundaries.
   - **Expected Failure**: Invalid inputs and error propagation contracts.
3. Run the test suite and confirm 100% green baseline before beginning refactoring.
