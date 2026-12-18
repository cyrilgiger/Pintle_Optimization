import shutil
from pathlib import Path

case_dir = Path("/home/cyrillyxj/Projects/Pintle_Optimization/Sensitivity_Analysis/cases2/case_0008")
proc_dirs = sorted(case_dir.glob("processor*"))
if not proc_dirs:
    raise RuntimeError("Could not find processor dirs")

# Only abort if a real directory (not a symlink) already exists
first_target = proc_dirs[0] / "constant" / "polyMesh"
if first_target.exists() and not first_target.is_symlink():
    raise RuntimeError("Real constant/polyMesh dir already exists in processor0")

# Find latest numeric time directory inside processor0
time_dirs = []
for d in proc_dirs[0].iterdir():
    if d.is_dir():
        try:
            time_dirs.append((float(d.name), d.name))
        except ValueError:
            pass

latest_t_poly = None
if time_dirs:
    latest_t_name = max(time_dirs)[1]
    if (proc_dirs[0] / latest_t_name / "polyMesh").exists():
        latest_t_poly = latest_t_name

if latest_t_poly:
    for p_dir in proc_dirs:
        const_dir = p_dir / "constant"
        const_dir.mkdir(exist_ok=True)
        target = const_dir / "polyMesh"
        src = p_dir / latest_t_poly / "polyMesh"

        # Clean up previous symlink if present
        if target.is_symlink():
            target.unlink()

        if not target.exists():
            shutil.copytree(src, target)

    print(f"[{case_dir.name}] Copied {latest_t_poly}/polyMesh -> constant/polyMesh across {len(proc_dirs)} processors")
else:
    print(f"[{case_dir.name}] Failed to find valid {latest_t_poly}/polyMesh to copy")