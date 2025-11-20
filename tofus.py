import sys
import os
import optparse
import logging

logging.basicConfig(level=logging.INFO)
LOGGER = logging.getLogger()
TOFUS_VERSION = "3.0"


# ---------------------------------------------------------------------------
# Utility: recursive search with your mdl*.py filter
# ---------------------------------------------------------------------------
def collect_scripts_from_dir_recursive(folder):
    """Return list of script files from folder and subfolders with mdl*.py filter."""
    scripts = []
    for root, dirs, files in os.walk(folder):
        for name in files:
            if (
                name.startswith("mdl")
                and name.endswith(".py")
                and not name.endswith("_extended.py")
            ):
                full_path = os.path.abspath(os.path.join(root, name))
                scripts.append(full_path)
    return scripts

def collect_scripts_from_dir(folder):
    """Return list of script files from *folder only* (no subfolders)."""
    scripts = []
    try:
        for name in os.listdir(folder):
            full_path = os.path.abspath(os.path.join(folder, name))
            if (
                os.path.isfile(full_path)
                and name.startswith("mdl")
                and name.endswith(".py")
                and not name.endswith("_extended.py")
            ):
                scripts.append(full_path)
    except OSError:
        LOGGER.critical(f"Cannot list directory '{folder}'")
        sys.exit(-1)

    return scripts

# ---------------------------------------------------------------------------
# OPTION -s : collect scripts directly from file/folder
# ---------------------------------------------------------------------------
def build_scripts_from_script_option(script):
    """Old behavior: -s FILE or -s DIR."""
    script = os.path.abspath(script)
    script_files = []

    if os.path.isfile(script):
        script_files.append(script)
        folder = os.path.dirname(script)
        if folder not in sys.path:
            sys.path.append(folder)

    elif os.path.isdir(script):
        if script not in sys.path:
            sys.path.append(script)
        script_files = collect_scripts_from_dir_recursive(script)

    else:
        LOGGER.critical(f"'{script}' is neither a file nor a directory")
        sys.exit(-1)

    return script_files


# ---------------------------------------------------------------------------
# OPTION -c : parse campaign file and apply INCLUDE/EXCLUDE logic
# ---------------------------------------------------------------------------
def build_scripts_from_campaign(campaign_path):
    """Parse the campaign file and build the final script_files list."""
    campaign_path = os.path.abspath(campaign_path)

    if not os.path.isfile(campaign_path):
        LOGGER.critical(f"Campaign file '{campaign_path}' does not exist")
        sys.exit(-1)

    base_dir = os.path.dirname(campaign_path)

    included_files = set()   # INCLUDE file
    included_dirs  = set()   # INCLUDE-ALL directory
    excluded_files = set()   # EXCLUDE file
    excluded_dirs  = set()   # EXCLUDE-ALL directory

    # ----------------------------
    # Read and interpret campaign
    # ----------------------------
    with open(campaign_path, "r") as f:
        for lineno, raw_line in enumerate(f, start=1):
            line = raw_line.strip()

            if not line:
                continue
            if line.startswith("#"):
                continue

            parts = line.split(None, 1)
            if len(parts) != 2:
                LOGGER.critical(
                    f"{campaign_path}:{lineno}: invalid line format: '{raw_line.strip()}'"
                )
                sys.exit(-1)

            cmd, path = parts

            # resolve relative paths based on the campaign directory
            if not os.path.isabs(path):
                path = os.path.join(base_dir, path)
            path = os.path.abspath(path)

            # -------------------------
            # INCLUDE
            # -------------------------
            if cmd == "INCLUDE":
                if not os.path.isfile(path):
                    LOGGER.critical(
                        f"{campaign_path}:{lineno}: INCLUDE path '{path}' does not exist"
                    )
                    sys.exit(-1)
                included_files.add(path)

                folder = os.path.dirname(path)
                if folder not in sys.path:
                    sys.path.append(folder)

            # -------------------------
            # EXCLUDE
            # -------------------------
            elif cmd == "EXCLUDE":
                excluded_files.add(path)

            # -------------------------
            # INCLUDE-ALL
            # -------------------------
            elif cmd == "INCLUDE-ALL":
                if not os.path.isdir(path):
                    LOGGER.critical(
                        f"{campaign_path}:{lineno}: INCLUDE-ALL path '{path}' is not a directory"
                    )
                    sys.exit(-1)
                included_dirs.add(path)
                if path not in sys.path:
                    sys.path.append(path)

            # -------------------------
            # EXCLUDE-ALL
            # -------------------------
            elif cmd == "EXCLUDE-ALL":
                excluded_dirs.add(path)

            else:
                LOGGER.critical(
                    f"{campaign_path}:{lineno}: unknown command '{cmd}'"
                )
                sys.exit(-1)

    # -------------------------------------------------------
    # 1) Build candidates: explicit INCLUDE + recursive INCLUDE-ALL
    # -------------------------------------------------------
    candidate_scripts = set(included_files)

    for d in included_dirs:
        if os.path.isdir(d):
            for s in collect_scripts_from_dir_recursive(d):
                candidate_scripts.add(s)

    # -------------------------------------------------------
    # 2) Remove EXCLUDE
    # -------------------------------------------------------
    candidate_scripts = {
        s for s in candidate_scripts
        if s not in excluded_files
    }

    # -------------------------------------------------------
    # 3) Remove EXCLUDE-ALL
    # -------------------------------------------------------
    normalized_excluded_dirs = []
    for d in excluded_dirs:
        if os.path.isdir(d):
            normalized_excluded_dirs.append(os.path.abspath(d))

    def is_under_excluded_dir(script_path):
        for d in normalized_excluded_dirs:
            if script_path.startswith(d + os.sep) or script_path == d:
                return True
        return False

    final_scripts = [
        s for s in sorted(candidate_scripts)
        if not is_under_excluded_dir(s)
    ]

    return final_scripts


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def main():
    p = optparse.OptionParser(
        usage="Usage : tofus [options]",
        version=TOFUS_VERSION,
        description=f"Tofus {TOFUS_VERSION}"
    )

    p.add_option("-s", "--script",
                 help="script file or script directory")

    p.add_option("-c", "--campaign",
                 help="campaign file defining INCLUDE/EXCLUDE rules")

    options, args = p.parse_args()

    # Mutually exclusive
    if options.script and options.campaign:
        LOGGER.critical("Options -s and -c are mutually exclusive")
        sys.exit(-1)

    # Must specify one
    if not options.script and not options.campaign:
        p.print_help()
        sys.exit(0)

    # Build script list
    if options.campaign:
        script_files = build_scripts_from_campaign(options.campaign)
        print(script_files)
    else:
        script_files = build_scripts_from_script_option(options.script)
        print(script_files)

    # No final scripts?
    if len(script_files) == 0:
        LOGGER.info("Nothing to execute")
        sys.exit(0)



if __name__ == "__main__":
    main()
