#!/usr/bin/env python3
"""Check a committed ARC figure bundle without regenerating plots or benchmarks."""
import argparse
import json
import os
from pathlib import Path

from build_visualizations import ROOT, require, sha, validate_files, validate_points


def check_inventory(entries, report, directory):
    """Require one PNG/PDF/SVG per figure and a matching validation inventory."""
    require(entries and len(entries) == report['figures'], 'Figure count differs from validation record')
    require(len({entry['name'] for entry in entries}) == len(entries), 'Duplicate figure names')
    names = []
    for entry in entries:
        files = entry['files']
        require(len(files) == 3 and {Path(name).suffix for name in files} == {'.png', '.pdf', '.svg'},
                f"Expected PNG, PDF and SVG exports for {entry['name']}")
        for name in files:
            path = Path(name)
            require(not path.is_absolute() and '..' not in path.parts, 'Export path escapes the figure bundle')
            require((directory/path).resolve().is_relative_to(directory.resolve()), 'Export symlink escapes the figure bundle')
        names.extend(files)
    require(len(names) == len(set(names)) == report['image_files'], 'Duplicate or missing image exports')
    expected = {str((directory/name).resolve()) for name in names}
    recorded = [str(Path(item['file']).resolve()) for item in report['files']]
    require(len(recorded) == len(set(recorded)) and set(recorded) == expected,
            'Validation inventory differs from figure manifest')
    return len(names)


def check_hashes(expected):
    require(expected, 'No source hashes were recorded')
    for name, digest in expected.items():
        path = Path(name)
        require(path.is_file() and sha(path) == digest, f'Missing or changed file: {name}')
    return len(expected)


def validate_bundle(directory):
    entries = json.loads((directory/'figures.json').read_text())
    report = json.loads((directory/'validation.json').read_text())
    require(report.get('status') == 'passed', 'Bundle was not successfully validated at generation time')
    images = check_inventory(entries, report, directory)
    source_count = check_hashes(report['input_sha256'])
    check_hashes({item['file']: item['sha256'] for item in report['files']})
    coordinates = validate_points(entries)
    require(coordinates == report['traced_coordinates'], 'Plotted-coordinate count differs from validation record')
    # Decode every PNG, render every PDF page and parse every SVG again.
    validate_files(entries, directory)
    return dict(figures=len(entries), image_files=images, source_files=source_count,
                traced_coordinates=coordinates, status='passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=Path('plots/arc'))
    args = parser.parse_args()
    os.chdir(ROOT)
    try:
        result = validate_bundle(args.directory)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f'Figure validation failed: {error}\n')
    print(f"PASS: {result['figures']} figures, {result['image_files']} exports, "
          f"{result['traced_coordinates']} traced coordinates; source and artifact hashes match")


if __name__ == '__main__':
    main()
