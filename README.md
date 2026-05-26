# FastBox Mystery Delivery System

Simulates one day of delivery operations: assigns packages to nearest agents,
simulates routes, computes distances, and generates a performance report.

## Usage

```bash
python delivery_system.py [input_file.json]
```

If no input file is provided, the system looks for:
1. `Python Assignment(Delivery System Test Cases)/test_case_1.json`
2. `base_case.json`
3. `base_case.json` (fallback in current directory)

### Outputs

- `report.json` — Full performance report with per-agent metrics and best agent
- `report.csv` — Best agent's details in CSV format

## Input Format

Warehouses and agents can be provided in two formats:

**Dict format** (used by test cases):
```json
{
  "warehouses": { "W1": [x, y], ... },
  "agents": { "A1": [x, y], ... }
}
```

**List format** (used by base_case.json):
```json
{
  "warehouses": [{ "id": "W1", "location": [x, y] }, ...],
  "agents": [{ "id": "A1", "location": [x, y] }, ...]
}
```

Packages always use list format with `"warehouse"` or `"warehouse_id"` keys:
```json
{
  "packages": [
    { "id": "P1", "warehouse": "W1", "destination": [x, y] },
    ...
  ]
}
```

## Assumptions & Design Decisions

### 1. Package-to-Agent Assignment (Tie-breaking)
When multiple agents are equally distant from a package's warehouse, the agent
with the lexicographically smallest ID is chosen. This ensures deterministic
behavior across runs.

### 2. Route Optimization
Agents reorder their assigned packages using a nearest-neighbour heuristic:
after delivering a package, the agent picks the next package whose warehouse
is closest to their current position. This is more efficient than processing
packages in input order (a simple TSP approximation).

### 3. Best Agent Selection
- Only agents that delivered at least one package are eligible for "best agent".
- If multiple agents tie on efficiency (distance per package), the one with the
  lexicographically smallest ID is chosen.
- If **no** agent delivered any packages, `best_agent` is `null` in the report
  and the CSV file is written with headers only (no data row).

### 4. Efficiency Metric
Efficiency = `total_distance / packages_delivered`. A lower value is better.
Agents with 0 deliveries get efficiency `0.0` (they are excluded from best-agent
consideration).

### 5. Simulation Delays
The `simulate_deliveries` function supports a `with_delays` mode (20% chance of
a 5–30 unit random delay per package). This is **not** used in the default run
since it produces non-deterministic results.

### 6. Input Validation
- Packages referencing unknown warehouse IDs raise a `ValueError`.
- Both `"warehouse"` and `"warehouse_id"` package keys are accepted for
  backwards compatibility.

### 7. Coordinate System
All locations are 2D integer coordinates. Distances are Euclidean (straight-line).

### 8. Output Precision
Floating-point values in the JSON report are formatted to 2 decimal places.

### 9. Route Log
The simulation tracks each agent's full route (sequence of positions visited),
but this log is **not** included in the output report to keep the report
concise. It is only used for the ASCII map visualization.
