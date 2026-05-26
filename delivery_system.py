"""
FastBox Mystery Delivery System
Simulates one day of delivery operations: assigns packages to nearest agents,
simulates routes, computes distances, and generates a performance report.
"""

import sys
import math
import os
import random
import csv


# ===================== Manual JSON Parser =====================

def parse_json(filepath):
    """Read and parse a JSON file without using the json module."""
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    content = content.strip()
    value, _ = parse_value(content, 0)
    return value


def skip_ws(s, i):
    """Skip whitespace characters."""
    while i < len(s) and s[i] in ' \t\n\r':
        i += 1
    return i


def parse_value(s, i):
    """Dispatch to the appropriate parser based on the first character."""
    i = skip_ws(s, i)
    if i >= len(s):
        raise ValueError("Unexpected end of input")
    ch = s[i]
    if ch == '{':
        return parse_object(s, i)
    elif ch == '[':
        return parse_array(s, i)
    elif ch == '"':
        return parse_string(s, i)
    elif ch in '-0123456789':
        return parse_number(s, i)
    elif s[i:i+4] == 'true':
        return True, i + 4
    elif s[i:i+5] == 'false':
        return False, i + 5
    elif s[i:i+4] == 'null':
        return None, i + 4
    else:
        raise ValueError(f"Unexpected character '{ch}' at position {i}")


def parse_string(s, i):
    """Parse a JSON string literal."""
    i += 1
    parts = []
    while i < len(s):
        ch = s[i]
        if ch == '"':
            return ''.join(parts), i + 1
        elif ch == '\\':
            i += 1
            if i >= len(s):
                raise ValueError("Unexpected end of string escape")
            esc = s[i]
            if esc == 'u':
                parts.append(chr(int(s[i+1:i+5], 16)))
                i += 4
            else:
                parts.append({'\\': '\\', '"': '"', '/': '/',
                              'b': '\b', 'f': '\f', 'n': '\n',
                              'r': '\r', 't': '\t'}.get(esc, esc))
            i += 1
        else:
            parts.append(ch)
            i += 1
    raise ValueError("Unterminated string")


def parse_number(s, i):
    """Parse a JSON number literal (int or float)."""
    start = i
    if s[i] == '-':
        i += 1
    while i < len(s) and s[i].isdigit():
        i += 1
    if i < len(s) and s[i] == '.':
        i += 1
        while i < len(s) and s[i].isdigit():
            i += 1
    if i < len(s) and s[i] in 'eE':
        i += 1
        if i < len(s) and s[i] in '+-':
            i += 1
        while i < len(s) and s[i].isdigit():
            i += 1
    raw = s[start:i]
    return (int(raw) if '.' not in raw and 'e' not in raw.lower()
            else float(raw)), i


def parse_object(s, i):
    """Parse a JSON object literal."""
    obj = {}
    i += 1
    i = skip_ws(s, i)
    if i < len(s) and s[i] == '}':
        return obj, i + 1
    while True:
        i = skip_ws(s, i)
        key, i = parse_string(s, i)
        i = skip_ws(s, i)
        if i >= len(s) or s[i] != ':':
            raise ValueError("Expected ':' in object")
        i += 1
        val, i = parse_value(s, i)
        obj[key] = val
        i = skip_ws(s, i)
        if i >= len(s):
            raise ValueError("Unexpected end of object")
        if s[i] == '}':
            return obj, i + 1
        elif s[i] == ',':
            i += 1
        else:
            raise ValueError(f"Expected ',' or '}}' in object, got '{s[i]}'")


def parse_array(s, i):
    """Parse a JSON array literal."""
    arr = []
    i += 1
    i = skip_ws(s, i)
    if i < len(s) and s[i] == ']':
        return arr, i + 1
    while True:
        val, i = parse_value(s, i)
        arr.append(val)
        i = skip_ws(s, i)
        if i >= len(s):
            raise ValueError("Unexpected end of array")
        if s[i] == ']':
            return arr, i + 1
        elif s[i] == ',':
            i += 1
        else:
            raise ValueError(f"Expected ',' or ']' in array, got '{s[i]}'")


# ===================== JSON Writer =====================

def write_json(obj, filepath):
    """Write a Python object to a JSON file manually."""
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(format_json(obj))


def format_json(obj, indent=0):
    """Format a Python object as a JSON string."""
    sp = "  "
    if obj is None:
        return "null"
    if isinstance(obj, bool):
        return "true" if obj else "false"
    if isinstance(obj, (int, float)):
        if isinstance(obj, float):
            return f"{obj:.2f}"
        return str(obj)
    if isinstance(obj, str):
        return '"' + obj.replace('\\', '\\\\').replace('"', '\\"') + '"'
    if isinstance(obj, list):
        if not obj:
            return "[]"
        items = [sp * (indent + 1) + format_json(v, indent + 1) for v in obj]
        return "[\n" + ",\n".join(items) + "\n" + sp * indent + "]"
    if isinstance(obj, dict):
        if not obj:
            return "{}"
        items = []
        for k, v in obj.items():
            items.append(sp * (indent + 1) + '"' + k + '": ' +
                         format_json(v, indent + 1))
        return "{\n" + ",\n".join(items) + "\n" + sp * indent + "}"
    return str(obj)


# ===================== Core Logic =====================

def euclidean(p1, p2):
    """Calculate Euclidean distance between two 2D points."""
    return math.sqrt((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2)


def load_data(filepath):
    """Parse the JSON input and normalise the data structures."""
    raw = parse_json(filepath)

    warehouses = raw["warehouses"]
    if isinstance(warehouses, dict):
        wh = {k: tuple(v) for k, v in warehouses.items()}
    else:
        wh = {w["id"]: tuple(w["location"]) for w in warehouses}

    agents_raw = raw["agents"]
    if isinstance(agents_raw, dict):
        agents = {k: tuple(v) for k, v in agents_raw.items()}
    else:
        agents = {a["id"]: tuple(a["location"]) for a in agents_raw}

    pkgs_raw = raw["packages"]
    packages = []
    for p in pkgs_raw:
        wid = p.get("warehouse") or p.get("warehouse_id")
        if wid not in wh:
            raise ValueError(
                f"Package {p['id']} references unknown warehouse '{wid}'"
            )
        packages.append({
            "id": p["id"],
            "warehouse": wid,
            "destination": tuple(p["destination"]),
        })
    return wh, agents, packages


def assign_packages(warehouses, agents, packages):
    """Assign each package to the nearest agent by Euclidean distance.

    Tie-breaking: when two agents are equally distant, the one with the
    lexicographically smallest ID is chosen (deterministic by sorted iteration).
    """
    sorted_aids = sorted(agents)
    assignments = {aid: [] for aid in agents}
    for pkg in packages:
        wh_loc = warehouses[pkg["warehouse"]]
        best_aid = min(sorted_aids,
                       key=lambda aid: euclidean(agents[aid], wh_loc))
        assignments[best_aid].append(pkg)
    return assignments


def simulate_deliveries(agents, warehouses, assignments,
                        with_delays=False, new_agent=None,
                        optimize_route=True):
    """
    Simulate deliveries for all agents.

    Each agent starts at their initial location and for each assigned
    package, travels to the warehouse then to the destination. Position
    is updated after each leg.

    When optimize_route is True (default), packages are reordered using a
    nearest-neighbour heuristic: the agent picks the next package whose
    warehouse is closest to their current position.
    """
    results = {}
    agent_positions = dict(agents)

    if new_agent:
        aid, loc = new_agent
        agent_positions[aid] = loc
        if aid not in assignments:
            assignments[aid] = []

    for aid in sorted(agent_positions):
        pos = agent_positions[aid]
        pkgs = list(assignments.get(aid, []))
        total = 0.0
        route_log = [("start", pos)]

        if optimize_route and pkgs:
            ordered = []
            remaining = pkgs[:]
            cur = pos
            while remaining:
                best = min(remaining,
                           key=lambda p: euclidean(
                               cur, warehouses[p["warehouse"]]))
                remaining.remove(best)
                ordered.append(best)
                cur = warehouses[best["warehouse"]]
            pkgs = ordered

        for pkg in pkgs:
            if with_delays and random.random() < 0.2:
                delay = random.uniform(5, 30)
                total += delay

            wh = warehouses[pkg["warehouse"]]
            dest = pkg["destination"]

            leg1 = euclidean(pos, wh)
            total += leg1
            pos = wh
            route_log.append((f"to {pkg['warehouse']} for {pkg['id']}", wh))

            leg2 = euclidean(pos, dest)
            total += leg2
            pos = dest
            route_log.append((f"deliver {pkg['id']}", dest))

        count = len(pkgs)
        results[aid] = {
            "packages_delivered": count,
            "total_distance": round(total, 2),
            "efficiency": round(total / count, 2) if count > 0 else 0.0,
            "route": route_log,
        }
    return results


def build_report(results):
    """Convert simulation results into the final report format."""
    report = {}
    for aid, r in results.items():
        report[aid] = {
            "packages_delivered": r["packages_delivered"],
            "total_distance": r["total_distance"],
            "efficiency": r["efficiency"],
        }
    active = {a: r for a, r in report.items() if r["packages_delivered"] > 0}
    best = min(active, key=lambda a: (active[a]["efficiency"], a)) if active else None
    report["best_agent"] = best
    return report


def export_top_csv(report, filepath):
    """Export the best agent's details to a CSV file."""
    best = report["best_agent"]
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(["agent", "packages_delivered", "total_distance", "efficiency"])
        if best is not None:
            info = report[best]
            w.writerow([best, info["packages_delivered"],
                        info["total_distance"], info["efficiency"]])


def ascii_map(warehouses, agents, results, width=40, height=20):
    """Print a simple ASCII map of routes."""
    all_x = [xy[0] for xy in warehouses.values()]
    all_x += [xy[0] for xy in agents.values()]
    all_y = [xy[1] for xy in warehouses.values()]
    all_y += [xy[1] for xy in agents.values()]
    for r in results.values():
        for _, pt in r["route"]:
            all_x.append(pt[0])
            all_y.append(pt[1])

    min_x, max_x = min(all_x), max(all_x)
    min_y, max_y = min(all_y), max(all_y)
    x_range = max_x - min_x or 1
    y_range = max_y - min_y or 1

    grid = [[' ' for _ in range(width)] for _ in range(height)]

    def to_grid(x, y):
        cx = int((x - min_x) / x_range * (width - 1))
        cy = int((y - min_y) / y_range * (height - 1))
        return cy, cx

    for wid, loc in warehouses.items():
        cy, cx = to_grid(*loc)
        grid[cy][cx] = 'W'

    for aid, loc in agents.items():
        cy, cx = to_grid(*loc)
        grid[cy][cx] = aid[0]

    for aid, r in results.items():
        route = r["route"]
        for step in range(1, len(route)):
            _, p1 = route[step - 1]
            _, p2 = route[step]
            y1, x1 = to_grid(*p1)
            y2, x2 = to_grid(*p2)
            steps_count = max(abs(x2 - x1), abs(y2 - y1))
            for t in range(1, steps_count):
                frac = t / steps_count
                mx = int(x1 + (x2 - x1) * frac)
                my = int(y1 + (y2 - y1) * frac)
                if 0 <= my < height and 0 <= mx < width and grid[my][mx] == ' ':
                    grid[my][mx] = '.'

    print("\n--- ASCII Route Map ---")
    print("+" + "-" * width + "+")
    for row in grid:
        print("|" + "".join(row) + "|")
    print("+" + "-" * width + "+")
    print(f"W=Warehouse, {chr(65)}-{chr(64+len(agents))}=Agent starts, .=Routes")


# ===================== Main =====================

def run_simulation(input_file, output_path):
    """Run simulation on a single input file and save reports."""
    print(f"Loading data from: {input_file}")
    warehouses, agents, packages = load_data(input_file)
    print(f"  Warehouses: {len(warehouses)}")
    print(f"  Agents: {len(agents)}")
    print(f"  Packages: {len(packages)}")

    # Assign packages to nearest agents
    assignments = assign_packages(warehouses, agents, packages)
    for aid, pkgs in sorted(assignments.items()):
        print(f"  {aid}: {[p['id'] for p in pkgs]}")

    # Simulate
    results = simulate_deliveries(agents, warehouses, assignments)

    # Build and save report
    report = build_report(results)
    write_json(report, output_path)
    print(f"\nReport saved to: {output_path}")

    print("\n" + format_json(report))

    # ASCII map
    ascii_map(warehouses, agents, results)

    # Export top performer to CSV
    csv_path = output_path.replace(".json", ".csv")
    export_top_csv(report, csv_path)
    print(f"Top performer exported to: {csv_path}")

    return warehouses, agents, packages, report


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))

    run_all = False
    if len(sys.argv) > 1:
        if sys.argv[1].lower() in ('all', '--all'):
            run_all = True
        else:
            input_file = sys.argv[1]
    else:
        # Default behavior: run test_case_1.json if it exists, otherwise fallback to base_case.json
        test_dir = os.path.join(script_dir, "Python Assignment(Delivery System Test Cases)")
        input_file = os.path.join(test_dir, "test_case_1.json")
        if not os.path.exists(input_file):
            input_file = os.path.join(script_dir, "base_case.json")
        if not os.path.exists(input_file):
            input_file = "base_case.json"

    if run_all:
        test_dir = os.path.join(script_dir, "Python Assignment(Delivery System Test Cases)")
        base_case_path = os.path.join(script_dir, "base_case.json")

        files_to_run = []
        if os.path.exists(base_case_path):
            files_to_run.append(("base_case.json", base_case_path))
        else:
            files_to_run.append(("base_case.json", "base_case.json"))

        for i in range(1, 11):
            filename = f"test_case_{i}.json"
            path = os.path.join(test_dir, filename)
            files_to_run.append((filename, path))

        summary_report = {}

        for display_name, file_path in files_to_run:
            if not os.path.exists(file_path):
                print(f"\nWarning: File '{file_path}' does not exist, skipping.")
                continue

            print(f"\n==================================================")
            print(f"Running simulation for: {display_name}")
            print(f"==================================================")

            name_without_ext = os.path.splitext(display_name)[0]
            output_report_path = os.path.join(script_dir, f"report_{name_without_ext}.json")

            warehouses, agents, packages, report = run_simulation(file_path, output_report_path)

            best_agent = report.get("best_agent")
            best_agent_info = report.get(best_agent) if best_agent else None

            summary_report[display_name] = {
                "warehouses_count": len(warehouses),
                "agents_count": len(agents),
                "packages_count": len(packages),
                "best_agent": best_agent,
                "best_agent_packages_delivered": best_agent_info["packages_delivered"] if best_agent_info else 0,
                "best_agent_efficiency": best_agent_info["efficiency"] if best_agent_info else 0.0
            }

        # Print the summary table
        print("\n\n" + "=" * 105)
        print(" " * 40 + "SIMULATION RUN SUMMARY")
        print("=" * 105)
        header = f"{'File':<22} | {'Warehouses':<10} | {'Agents':<8} | {'Packages':<8} | {'Best Agent':<10} | {'Delivered':<9} | {'Efficiency':<10}"
        print(header)
        print("-" * 105)
        for name, stats in summary_report.items():
            best_agent = stats["best_agent"] or "None"
            efficiency = f"{stats['best_agent_efficiency']:.2f}" if stats["best_agent"] else "N/A"
            delivered = str(stats["best_agent_packages_delivered"]) if stats["best_agent"] else "0"

            row = f"{name:<22} | {stats['warehouses_count']:<10} | {stats['agents_count']:<8} | {stats['packages_count']:<8} | {best_agent:<10} | {delivered:<9} | {efficiency:<10}"
            print(row)
        print("=" * 105 + "\n")

        summary_path = os.path.join(script_dir, "report_summary.json")
        write_json(summary_report, summary_path)
        print(f"Aggregated summary report saved to: {summary_path}")

    else:
        if not os.path.exists(input_file):
            print(f"Error: Input file '{input_file}' not found.")
            sys.exit(1)
        output_path = os.path.join(script_dir, "report.json")
        run_simulation(input_file, output_path)


if __name__ == "__main__":
    main()
