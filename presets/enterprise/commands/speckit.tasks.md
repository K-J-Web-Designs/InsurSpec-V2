
---

## Enterprise Add-On: Essential Test Triad & Anti-Slop Criteria

1. For every behavioral task, require **Essential Test Triad** coverage: Happy Path, Key Boundary, and Expected Failure (using parameterized tests where appropriate).
2. Prohibit placeholder stubs (`TODO`, `NotImplementedError`) and empty exception handlers in all task acceptance criteria.
