#!/usr/bin/env python3
"""Recompute final-report tables and figures from committed ARC raw records."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from collections import defaultdict
from analyze import summarize

FULL = [('Uniform 100k','full-341571-pr-uniform-100k-1m'),('Skewed 100k','full-341570-pr-skewed-100k-1m'),('Hub 100k','full-341572-pr-hub-100k-1m'),('Local 100k','full-341573-pr-local-100k-1m'),('Permuted 100k','full-341574-pr-local-permuted-100k-1m'),('Wiki-Vote','full-358066-wiki-Vote.txt'),('web-Google','full-358067-web-Google.txt'),('Uniform 1M','full-358068-pr-uniform-1m-10m'),('Skewed 1M','full-358069-pr-skewed-1m-10m')]
POLICIES={'static':('Static blocks',0,'#0072B2','s'),'dynamic':('Dynamic 64',64,'#D55E00','^'),'guided':('Guided 64',64,'#009E73','D'),'edge-balanced':('Edge-balanced',0,'#8B51A5','o')}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=Path('report/acm/generated'))
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size':8,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    hashes={}; audit=[]; tables={}; raw_runs={}
    def load(name, configurations):
        path=Path('results')/name/'raw.jsonl'
        rows=[json.loads(x) for x in path.read_text().splitlines() if x.strip()]
        hashes[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
        meta_path=path.parent/'metadata.json';meta=json.loads(meta_path.read_text())
        hashes[str(meta_path)]=hashlib.sha256(meta_path.read_bytes()).hexdigest()
        groups=defaultdict(list)
        for r in rows:
            assert r['verified'] and r['iterations']==100 and r['max_iterations']==100 and r['tolerance']==0 and r['damping']==.85
            assert r['binary_sha256']==meta['binary_sha256'] and r['graph_sha256']==meta['graphs_sha256'][r['graph']]
            groups[r['graph'],r['block']].append(r)
        chosen=[];excluded=[]
        for (graph,block),group in sorted(groups.items()):
            keys=[(r['strategy'],r['actual_threads'],r['chunk']) for r in group]
            assert len(keys)==len(set(keys)) and set(keys)<=configurations
            if set(keys)==configurations:chosen.extend(group)
            else:
                assert name=='full-358069-pr-skewed-1m-10m' and block==6 and len(group)==60
                excluded.append({'block':block,'count':len(group)})
        assert ('finished_utc' in meta) or name=='full-358069-pr-skewed-1m-10m'
        audit.append({'run':name,'collected':len(rows),'selected':len(chosen),'excluded':excluded,'hostname':meta['hostname']})
        raw_runs[name]=chosen
        return chosen
    conf={('serial',1,0)}|{('edge-balanced',t,0) for t in (1,2,4,8,16)}|{(s,t,c) for s in ('static','dynamic','guided') for t in (1,2,4,8,16) for c in (0,16,64,256)}
    for label,name in FULL:
        rows=load(name,conf)
        tables[label]=summarize(rows)
        if name.endswith('1m-10m') or name.startswith('full-35806'):assert audit[-1]['hostname']=='c11'
        for metric,stem in [('kernel_seconds','kernel'),('total_seconds','total')]:
            out=summarize(rows,metric)
            with (a.output/(name+'-'+stem+'.csv')).open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
    lines=[]
    for label,_ in FULL:
        r=min((r for r in tables[label] if r['threads']==16),key=lambda r:r['median_seconds'])
        strategy={'edge-balanced':'Edge-balanced','static':'Static','dynamic':'Dynamic','guided':'Guided'}[r['strategy']]
        lines.append(f"{label} & {strategy} & {r['chunk']} & {r['samples']} & {r['median_seconds']*1000:.2f} & {r['speedup']:.2f} & {r['efficiency']*100:.1f} \\\\")
    (a.output/'winners.tex').write_text('\n'.join(lines)+'\n')
    def save(fig,name):
        fig.savefig(a.output/(name+'.pdf'),bbox_inches='tight')
        fig.savefig(a.output/(name+'.png'),bbox_inches='tight',dpi=200)
        plt.close(fig)
    fig,axes=plt.subplots(2,2,figsize=(7,4.1),sharex=True)
    for ax,label in zip(axes.flat,['Wiki-Vote','web-Google','Uniform 1M','Skewed 1M']):
        for policy,(title,chunk,color,marker) in POLICIES.items():
            rs=sorted((r for r in tables[label] if r['strategy']==policy and r['chunk']==chunk),key=lambda r:r['threads'])
            ax.plot([r['threads'] for r in rs],[r['speedup'] for r in rs],label=title,color=color,marker=marker,ms=4,lw=1.2)
            ax.fill_between([r['threads'] for r in rs],[r['speedup_ci_low'] for r in rs],[r['speedup_ci_high'] for r in rs],color=color,alpha=.1)
        ax.set_title(label,fontsize=9);ax.set_xticks([1,2,4,8,16]);ax.grid(alpha=.2);ax.set_ylabel('Paired speedup')
    for ax in axes[1]:ax.set_xlabel('Threads')
    handles,labels=axes[0,0].get_legend_handles_labels();fig.legend(handles,labels,loc='upper center',ncol=4,frameon=False)
    fig.tight_layout(rect=(0,0,1,.94));save(fig,'extension-scaling')
    affinity={}
    ac={c for c in conf if c[2] in (0,64)}
    for policy in ('close','spread'):
        affinity[policy]=summarize(load('affinity-358070/'+policy,ac))
    key=lambda r:(Path(r['graph']).name,r['strategy'],r.get('threads',r.get('actual_threads')),r['chunk'])
    indexed={p:{key(r):r for r in rows} for p,rows in affinity.items()}
    assert indexed['close'].keys()==indexed['spread'].keys()
    for k in indexed['close']:
        for field in ('graph_sha256','binary_sha256'):
            c=next(r for r in raw_runs['affinity-358070/close'] if key(r)==k)
            s=next(r for r in raw_runs['affinity-358070/spread'] if key(r)==k)
            assert c[field]==s[field]
    fig,ax=plt.subplots(figsize=(3.35,2.1));positions=range(4);aff_lines=[]
    for gi,(graph,title,color) in enumerate([('pr-local-100k-1m.mtx','Local','#0072B2'),('pr-local-permuted-100k-1m.mtx','Permuted','#D55E00')]):
        ratios=[]
        for policy,(label,chunk,_,_) in POLICIES.items():
            k=(graph,policy,16,chunk);c=indexed['close'][k];s=indexed['spread'][k];ratio=s['median_seconds']/c['median_seconds'];ratios.append(ratio)
            aff_lines.append(f"{title} & {label} & {c['median_seconds']*1000:.3f} & {s['median_seconds']*1000:.3f} & {ratio:.3f} \\\\")
        ax.plot(positions,ratios,marker='o',label=title,color=color,ms=4)
    ax.axhline(1,color='#777777',ls='--',lw=.8);ax.set_xticks(list(positions),['Static','Dyn. 64','Guid. 64','Edge-bal.']);ax.set_ylabel('Spread / close median time');ax.legend(frameon=False,ncol=2,fontsize=7);ax.grid(axis='y',alpha=.2);fig.tight_layout();save(fig,'affinity')
    (a.output/'affinity.tex').write_text('\n'.join(aff_lines)+'\n')
    perf=Path('results/affinity-358070/perf/perf.csv');hashes[str(perf)]=hashlib.sha256(perf.read_bytes()).hexdigest()
    perf_rows=[]
    for row in csv.reader(perf.read_text().splitlines()):
        if not row or row[0].startswith('#'):continue
        assert len(row)>=6 and float(row[0])>0 and 0<float(row[5])<=100
        perf_rows.append(f"{row[2]} & {int(row[0]):,} & {float(row[5]):.2f} \\\\")
    (a.output/'perf.tex').write_text('\n'.join(perf_rows)+'\n')
    (a.output/'audit.json').write_text(json.dumps({'inputs_sha256':hashes,'runs':audit,'selection':'Exclude the entire incomplete block 6 of job 358069; keep blocks 0 through 5.','figures':'extension-scaling: paired speedup and bootstrap limits from generated CSVs at fixed chunks; affinity: ratio of policy median kernel times at p=16.'},indent=2)+'\n')
    print('PASS:',sum(r['selected'] for r in audit),'selected timing records;',sum(r['collected'] for r in audit),'collected; report evidence generated')

if __name__=='__main__':main()
