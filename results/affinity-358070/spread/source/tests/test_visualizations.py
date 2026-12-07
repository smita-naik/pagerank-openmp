"""Plotting-only regression tests. Never runs PageRank or a graph generator."""
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from plot import FIXED_CHUNKS, read_summary, point
from arc_figures import select
from build_visualizations import validate_points
from validate_visualizations import check_inventory, check_hashes
from build_visualizations import sha


class VisualizationTests(unittest.TestCase):
    def test_fixed_selection_keeps_one_chunk_at_all_threads(self):
        rows = read_summary(ROOT/'results/full-341570-pr-skewed-100k-1m/summary.csv', ROOT)
        for strategy, chunk in FIXED_CHUNKS.items():
            selected = select(rows, strategy)
            self.assertEqual({int(r['chunk']) for r in selected}, {chunk})
            self.assertEqual(len(selected), 1 if strategy=='serial' else 5)

    def test_derived_ratio_has_two_exact_source_cells(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'summary.csv'
            path.write_text('graph,strategy,threads,chunk,median_seconds,edge_imbalance\na,static,16,0,2,\nb,static,16,0,3,\n')
            rows = read_summary(path)
            self.assertEqual(rows[0]['edge_imbalance'], '')
            ratio = point(rows[1], 'median_seconds', other=rows[0])
            self.assertEqual(ratio['value'], 1.5)
            self.assertEqual(validate_points([dict(name='ratio',points=[ratio])]),1)
            ratio['value']=9
            with self.assertRaises(ValueError):
                validate_points([dict(name='ratio',points=[ratio])])

    def test_two_winner_definitions_are_not_confused(self):
        for run in ['full-341570-pr-skewed-100k-1m','full-341572-pr-hub-100k-1m']:
            rows=read_summary(ROOT/'results'/run/'summary.csv',ROOT)
            rows=[r for r in rows if r['threads']=='16']
            speed=max(rows,key=lambda r:float(r['speedup']))
            runtime=min(rows,key=lambda r:float(r['median_seconds']))
            self.assertNotEqual((speed['strategy'],speed['chunk']),(runtime['strategy'],runtime['chunk']))

    def test_inventory_rejects_missing_formats_and_duplicate_exports(self):
        entries=[dict(name='chart',files=['chart.png','chart.pdf','chart.svg'])]
        report=dict(figures=1,image_files=3,files=[dict(file='bundle/'+name) for name in entries[0]['files']])
        self.assertEqual(check_inventory(entries,report,Path('bundle')),3)
        for names in [['chart.png','chart.pdf'], ['chart.png','chart.png','chart.svg']]:
            with self.assertRaises(ValueError):
                check_inventory([dict(name='chart',files=names)],report,Path('bundle'))

    def test_inventory_rejects_paths_outside_bundle(self):
        for svg in ['../outside.svg','/tmp/outside.svg']:
            entries=[dict(name='chart',files=['chart.png','chart.pdf',svg])]
            with self.assertRaises(ValueError):
                check_inventory(entries,dict(figures=1),Path('bundle'))

    def test_hash_check_detects_modified_and_missing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'measurement.csv'
            path.write_text('time\n1.0\n')
            expected={str(path):sha(path)}
            self.assertEqual(check_hashes(expected),1)
            path.write_text('time\n9.0\n')
            with self.assertRaises(ValueError):check_hashes(expected)
            with self.assertRaises(ValueError):check_hashes({str(Path(tmp)/'missing.csv'):'absent'})


if __name__=='__main__':
    unittest.main()
