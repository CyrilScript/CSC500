"""Build the first IEEE-style course-paper draft from the frozen full study.

Optional dependencies: requirements-report.txt. This does not rerun experiments.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import html
import json
import re

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch
from docx import Document
from docx.enum.section import WD_SECTION_START
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'results/full_2026-11-14'
ASSETS = ROOT / 'reports/assets/paper'
STUDY_COMMIT = '52f6f7c31562c1ba3ba8f08e76c0143593fc969c'
TITLE = 'Hop Constrained Routing for Flexible Advance Network Reservations'


def make_figures(summary, extra):
    ASSETS.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.family': 'DejaVu Serif', 'font.size': 8,
                         'axes.labelsize': 8, 'xtick.labelsize': 8,
                         'ytick.labelsize': 8, 'axes.spines.top': False,
                         'axes.spines.right': False})
    fig, ax = plt.subplots(figsize=(3.45, 1.22), dpi=320)
    pos = {'s': (.2, .30), 'b': (1.10, .95),
           'a': (2.0, .30), 'd': (3.1, .30)}
    for u, v, label, xy in [
            ('s', 'b', '10', (.59, .81)),
            ('b', 'a', '10', (1.62, .81)),
            ('s', 'a', '4 then 8', (1.10, .08)),
            ('a', 'd', '10', (2.55, .53))]:
        ax.add_patch(FancyArrowPatch(pos[u], pos[v], arrowstyle='-|>',
                                    mutation_scale=10, shrinkA=9,
                                    shrinkB=9, linewidth=1, color='black'))
        ax.text(*xy, label, ha='center', va='center', fontsize=8)
    for label, xy in pos.items():
        ax.add_patch(Circle(xy, .11, facecolor='white', edgecolor='black'))
        ax.text(*xy, label, ha='center', va='center', fontsize=9)
    ax.set(xlim=(0, 3.35), ylim=(-.05, 1.13))
    ax.axis('off')
    fig.tight_layout(pad=.2)
    fig.savefig(ASSETS / 'example.png', facecolor='white', dpi=320)
    plt.close(fig)

    names = ['hops_2', 'default', 'hops_6', 'hops_unbounded']
    fig, axes = plt.subplots(2, 1, figsize=(3.45, 3.05), dpi=320,
                             sharex=True)
    acceptance = [summary[n, 'dp']['acceptance_percent'] for n in names]
    axes[0].bar(range(4), acceptance, width=.52, color='#444444')
    axes[0].set(ylabel='Accepted requests (%)', ylim=(0, 110))
    axes[0].set_title('(a) All 200 matched requests', fontsize=8, loc='left')
    for i, v in enumerate(acceptance):
        axes[0].text(i, v + 2, f'{v:g}', ha='center', fontsize=8)
    cohort = extra['shared_accepted_cohort']
    axes[1].plot(range(4), [r['mean_finish'] for r in cohort],
                 color='black', marker='o', markersize=4)
    axes[1].set(ylabel='Mean finish (time units)', xlabel='Hop limit H',
                ylim=(9, 17.6), xticks=range(4),
                xticklabels=['2', '4', '6', '49'])
    axes[1].set_title('(b) Same 71 accepted requests', fontsize=8, loc='left')
    for i, row in enumerate(cohort):
        axes[1].text(i, row['mean_finish'] + .3,
                     f"{row['mean_finish']:.2f}", ha='center', fontsize=8)
    fig.tight_layout(pad=.45, h_pad=.9)
    fig.savefig(ASSETS / 'hop_effect.png', facecolor='white', dpi=320)
    plt.close(fig)

    with (RESULTS / 'paired_runtime.csv').open(newline='') as f:
        ratios = list(csv.DictReader(f))
    labels = ['Default', 'n = 20', 'n = 100', 'Degree = 8',
              'R = 0', 'R = 100', 'D = 50', 'D = 500',
              'H = 2', 'H = 6', 'H = 49']
    med = [float(r['median_seed_paired_DP_over_BFS']) for r in ratios]
    lo = [float(r['bootstrap95_low']) for r in ratios]
    hi = [float(r['bootstrap95_high']) for r in ratios]
    fig, ax = plt.subplots(figsize=(3.45, 2.9), dpi=320)
    ax.errorbar(med, range(len(med)),
                xerr=[[a-b for a,b in zip(med,lo)],
                      [b-a for a,b in zip(med,hi)]],
                fmt='o', markersize=3, capsize=2, color='black', linewidth=.8)
    ax.axvline(1, color='#777777', linestyle='--', linewidth=.8)
    ax.set(yticks=range(len(labels)), yticklabels=labels,
           xlabel='Paired runtime ratio DP / BFS', xlim=(.93, 2.45))
    ax.invert_yaxis()
    ax.grid(axis='x', color='#dddddd', linewidth=.5)
    fig.tight_layout(pad=.4)
    fig.savefig(ASSETS / 'runtime_ratio.png', facecolor='white', dpi=320)
    plt.close(fig)


def font(run, size=None):
    run.font.name = 'Times New Roman'
    run.font.color.rgb = RGBColor(0, 0, 0)
    pr = run._r.get_or_add_rPr()
    rf = pr.find(qn('w:rFonts'))
    if rf is None:
        rf = OxmlElement('w:rFonts'); pr.insert(0, rf)
    rf.set(qn('w:ascii'), 'Times New Roman')
    rf.set(qn('w:hAnsi'), 'Times New Roman')
    if size is not None:
        run.font.size = Pt(size)


def rich(p, text, size=None):
    state = {'b': False, 'i': False, 'sub': False, 'sup': False}
    for part in re.split(r'(<\/?(?:b|i|sub|sup)>)', text):
        if re.fullmatch(r'</?(b|i|sub|sup)>', part):
            state[part.strip('</>')] = not part.startswith('</')
        elif part:
            r = p.add_run(html.unescape(part)); font(r, size)
            if state['b']: r.bold = True
            if state['i']: r.italic = True
            if state['sub']: r.font.subscript = True
            if state['sup']: r.font.superscript = True
    return p


def mr(text):
    r = OxmlElement('m:r')
    p = OxmlElement('m:rPr'); s = OxmlElement('m:sty')
    s.set(qn('m:val'), 'p'); p.append(s); r.append(p)
    w = OxmlElement('w:rPr'); z = OxmlElement('w:sz')
    z.set(qn('w:val'), '19'); w.append(z); r.append(w)
    t = OxmlElement('m:t'); t.set(qn('xml:space'), 'preserve')
    t.text = str(text); r.append(t)
    return r


def me(name, value):
    e = OxmlElement(name)
    for v in value if isinstance(value, list) else [value]:
        e.append(mr(v) if isinstance(v, str) else v)
    return e


def sub(base, idx):
    e = OxmlElement('m:sSub')
    e.append(me('m:e', base)); e.append(me('m:sub', idx))
    return e


def frac(num, den):
    e = OxmlElement('m:f')
    e.append(me('m:num', num)); e.append(me('m:den', den))
    return e


class Paper:
    def __init__(self):
        self.doc = Document()
        self.md = []
        sec = self.doc.sections[0]
        sec.page_width = Inches(8.5); sec.page_height = Inches(11)
        sec.top_margin = Inches(.75); sec.bottom_margin = Inches(1)
        sec.left_margin = Inches(.625); sec.right_margin = Inches(.625)
        sec.header_distance = Inches(.25); sec.footer_distance = Inches(.4)
        for name in ['Normal', 'Title', 'Subtitle', 'Heading 1',
                     'Heading 2', 'Heading 3', 'Caption']:
            sty = self.doc.styles[name]
            sty.font.name = 'Times New Roman'; sty.font.size = Pt(10)
            sty.font.color.rgb = RGBColor(0,0,0)
            sty.font.underline = False
            pr = sty._element.get_or_add_rPr()
            fonts = OxmlElement('w:rFonts')
            fonts.set(qn('w:ascii'), 'Times New Roman')
            fonts.set(qn('w:hAnsi'), 'Times New Roman'); pr.append(fonts)
            pf = sty.paragraph_format
            pf.line_spacing = 1; pf.space_after = Pt(3)
            pf.space_before = Pt(0); pf.widow_control = True
            for b in list(sty._element.xpath('.//w:pBdr')):
                b.getparent().remove(b)
        self.doc.styles['Normal'].paragraph_format.first_line_indent = Inches(.14)
        self.doc.styles['Title'].font.size = Pt(24)
        self.doc.styles['Title'].font.bold = False
        self.doc.styles['Title'].paragraph_format.space_after = Pt(9)
        for name in ['Heading 1','Heading 2']:
            sty=self.doc.styles[name]; sty.font.size=Pt(10)
            sty.font.bold=False; sty.paragraph_format.keep_with_next=True
            sty.paragraph_format.space_before=Pt(7)
            sty.paragraph_format.space_after=Pt(4)
        self.doc.styles['Heading 1'].paragraph_format.alignment=WD_ALIGN_PARAGRAPH.CENTER
        self.doc.styles['Heading 1'].font.small_caps=True
        self.doc.styles['Heading 2'].font.italic=True
        self.doc.styles['Caption'].font.size=Pt(8.5)
        self.doc.styles['Caption'].font.italic=False
        self.doc.styles['Caption'].font.bold=False
        footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
        fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE')
        footer._p.append(fld)
        cp=self.doc.core_properties
        cp.title=TITLE;cp.author='Cyril Mmojekwu'
        cp.subject='CSC 500 first research paper draft based on the completed full evaluation'
        cp.keywords='advance reservation; hop limit; bottleneck routing; reproducibility'
        cp.comments=''

    def p(self, text, style=None, indent=True, size=None):
        p=self.doc.add_paragraph(style=style)
        rich(p,text,size)
        if not style: p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
        if not indent: p.paragraph_format.first_line_indent=Inches(0)
        self.md.extend([text.replace('<b>','**').replace('</b>','**')
                        .replace('<i>','*').replace('</i>','*'),''])
        return p

    def h(self, text, level=1):
        p=self.p(text, 'Heading '+str(level), indent=False)
        self.md[-2]='#'*(level+1)+' '+text
        return p

    def equation(self, parts, latex, number):
        p=self.doc.add_paragraph()
        p.paragraph_format.first_line_indent=Inches(0)
        p.paragraph_format.space_before=Pt(3);p.paragraph_format.space_after=Pt(5)
        p.paragraph_format.tab_stops.add_tab_stop(Inches(3.45),WD_TAB_ALIGNMENT.RIGHT)
        eq=OxmlElement('m:oMath')
        for part in parts:eq.append(mr(part) if isinstance(part,str) else part)
        p._p.append(eq);font(p.add_run('\t('+str(number)+')'),9)
        self.md.extend(['$$',latex+r'\tag{'+str(number)+'}','$$',''])

    def caption(self, text):
        p=self.p(text,'Caption',indent=False)
        p.paragraph_format.keep_with_next=True
        return p

    def table(self, caption, headers, rows, widths):
        self.caption(caption)
        t=self.doc.add_table(rows=1,cols=len(headers))
        t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
        pr=t._tbl.tblPr
        w=pr.find(qn('w:tblW'));w.set(qn('w:w'),str(int(sum(widths)*1440)));w.set(qn('w:type'),'dxa')
        borders=OxmlElement('w:tblBorders')
        for side in ['top','left','bottom','right','insideH','insideV']:
            e=OxmlElement('w:'+side);e.set(qn('w:val'),'single')
            e.set(qn('w:sz'),'4');e.set(qn('w:color'),'D9D9D9');borders.append(e)
        pr.append(borders)
        mar=OxmlElement('w:tblCellMar')
        for side,value in [('top',45),('bottom',45),('left',55),('right',55)]:
            e=OxmlElement('w:'+side);e.set(qn('w:w'),str(value));e.set(qn('w:type'),'dxa');mar.append(e)
        pr.append(mar)
        for col,width in zip(t.columns,widths):col.width=Inches(width)
        for i,values in enumerate([headers]+rows):
            cells=t.rows[0].cells if i==0 else t.add_row().cells
            for j,(cell,text) in enumerate(zip(cells,values)):
                cell.width=Inches(widths[j]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                p=cell.paragraphs[0];p.paragraph_format.first_line_indent=Inches(0)
                p.paragraph_format.space_after=Pt(0);p.paragraph_format.line_spacing=1
                p.paragraph_format.keep_with_next=i<len(rows)
                p.alignment=WD_ALIGN_PARAGRAPH.LEFT if j==0 else WD_ALIGN_PARAGRAPH.CENTER
                rich(p,str(text),8.5)
                if i==0:
                    for r in p.runs:r.bold=True
                    sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'EDEDED');cell._tc.get_or_add_tcPr().append(sh)
            trpr=t.rows[i]._tr.get_or_add_trPr();trpr.append(OxmlElement('w:cantSplit'))
            if i==0:trpr.append(OxmlElement('w:tblHeader'))
        self.md.extend(['| '+' | '.join(headers)+' |',
                        '| '+' | '.join('---' for _ in headers)+' |'])
        self.md.extend('| '+' | '.join(map(str,r))+' |' for r in rows);self.md.append('')
        spacer=self.doc.add_paragraph()
        spacer.paragraph_format.space_after=Pt(0)
        spacer.paragraph_format.line_spacing=Pt(3)
        font(spacer.add_run(''),3)

    def figure(self, name, caption):
        p=self.doc.add_paragraph()
        p.paragraph_format.first_line_indent=Inches(0)
        p.paragraph_format.keep_with_next=True
        p.paragraph_format.space_before=Pt(5);p.paragraph_format.space_after=Pt(2)
        p.add_run().add_picture(str(ASSETS/name),width=Inches(3.45))
        inline=p._p.xpath('.//wp:docPr')[0];inline.set('descr',caption)
        q=self.p(caption,'Caption',indent=False)
        q.paragraph_format.keep_with_next=False
        self.md[-2:] = ['!['+caption+'](assets/paper/'+name+')','']

    def algorithm(self, title, inputs, lines):
        self.caption(title)
        p=self.p('<i>'+inputs+'</i>',indent=False,size=8.5)
        p.paragraph_format.space_after=Pt(2);p.paragraph_format.keep_with_next=True
        self.md.extend(['```text'])
        for i,line in enumerate(lines):
            p=self.doc.add_paragraph()
            p.paragraph_format.first_line_indent=Inches(0)
            p.paragraph_format.space_after=Pt(0)
            p.paragraph_format.keep_with_next=i<len(lines)-1
            p.paragraph_format.line_spacing=1
            font(p.add_run(line),8.5);self.md.append(line)
        self.md.extend(['```',''])
        self.doc.add_paragraph().paragraph_format.space_after=Pt(0)


def build(output):
    manifest=json.loads((RESULTS/'manifest.json').read_text())
    for name,expected in manifest['protocol']['source_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==expected, name
    data=json.loads((RESULTS/'summary.json').read_text())
    by={(r['setting'],r['method']):r for r in data['summary']}
    extra=json.loads((RESULTS/'additional_analysis.json').read_text())
    audit=json.loads((RESULTS/'verification.json').read_text())
    assert audit['violations']==0 and audit['request_setting_combinations']==2200
    assert audit['measurement_rows']==6600 and audit['independently_rebuilt_schedules']==60
    assert all(by[name,'dp']['accepted']==by[name,'bfs']['accepted']
               for name,method in by if method=='dp')
    make_figures(by,extra)
    x=Paper();p=x.p;h=x.h
    title=p(TITLE,'Title',indent=False);title.alignment=WD_ALIGN_PARAGRAPH.CENTER
    x.md[-2]='# '+TITLE
    a=p('Cyril Mmojekwu\nDepartment of Computer Science\nCSUDH\nCarson California USA',indent=False)
    a.alignment=WD_ALIGN_PARAGRAPH.CENTER;a.paragraph_format.space_after=Pt(5)
    a=p('<i>CSC 500 course paper first draft November 14 2026</i>',indent=False,size=9)
    a.alignment=WD_ALIGN_PARAGRAPH.CENTER;a.paragraph_format.space_after=Pt(10)
    sec=x.doc.add_section(WD_SECTION_START.CONTINUOUS)
    cols=sec._sectPr.find(qn('w:cols'));cols.set(qn('w:num'),'2');cols.set(qn('w:space'),'360')
    p('<b>Abstract—</b>Flexible advance reservation chooses a route, rate, and start time to transfer a fixed data volume before a deadline. A maximum hop count restricts the route itself and can exclude an otherwise attractive widest path. This paper integrates hop-layer dynamic programming with exact event-window search and compares it with threshold search using BFS and a baseline with no active hop restriction. The analysis establishes event-boundary completeness, path feasibility, and safe pruning for a fixed-path, constant-rate model. A completed synthetic study retains eleven settings, ten seeds, and twenty queries per setting and seed, producing 2,200 request cases and 6,600 method records. The constrained methods agree on every case; a separate path-and-time oracle also agrees on 500 small random instances. At the default, constrained acceptance is 194/200 and mean completion penalty is 30.1% on jointly accepted requests. Threshold/BFS has lower median runtime in all settings, while DP uses less additional traced Python heap in this implementation. These results establish an exact, reproducible comparison under the stated model, with workload and preprocessing choices limiting generalization.',indent=False)
    p('<b>Index Terms—</b>advance reservation, hop constraint, widest path, dynamic programming, experimental validation',indent=False,size=9)

    h('I Introduction')
    p('An advance reservation system must account for bandwidth already promised to other transfers. The route that can carry the most data now may become unavailable before a transfer finishes, while waiting can expose a faster option. A flexible request therefore specifies data volume and a permissible time interval rather than one fixed start time and rate. Balman et al. [1] develop this reservation perspective for time-dependent network capacity.')
    p('A maximum hop count adds a requirement that cannot generally be satisfied by finding one unconstrained widest path and rejecting it when it is too long. A narrower route within the hop limit may remain feasible. Choosing only a minimum-hop route can also miss a wider route that still satisfies the allowed number of edges. A correct method must optimize bandwidth while retaining enough information to enforce the route-length bound.')
    p('The objective studied here is earliest completion for one new request over a frozen background schedule. Each transfer uses one route and one constant rate throughout its duration. Waiting before the transfer is allowed. Pausing, changing routes, and varying rate after admission are outside the model. This focused setting isolates the routing and timing effect of the hop constraint before introducing policies for competing new requests.')
    p('The paper asks three questions. RQ1: does the implementation return an exact feasible optimum, including event-boundary cases? RQ2: what completion and acceptance cost results from limiting hops on the same workloads? RQ3: how do hop-layer DP and threshold/BFS compare in runtime and additional Python allocations as the tested factors change? The analysis addresses exactness, and independent checks and a paired synthetic study provide implementation evidence.')
    p('The contribution is a complete integration and evaluation of established routing ideas in this reservation model. It includes a layered bottleneck formulation, a boundary-aware correctness argument, safe pruning, an independently audited workload pipeline, and archived measurements. Neither hop restrictions nor Bellman-style dynamic programming are claimed as new. The measured outcome is also specific: BFS is faster on these workloads, while the implemented DP allocates less additional traced heap. The evidence supports this tradeoff rather than a universal performance ranking.')

    h('II Related Work')
    p('Balman et al. [1] search time windows to suggest reservations from a user-specified volume, time bounds, and maximum rate. Their paper also discusses hop-based reachable-node filtering and evaluates a configuration without an active hop limit. A reachable-node filter alone does not bound the length of every route inside the resulting subgraph. The present formulation therefore tracks the edge count of the selected route explicitly; it does not claim to reproduce or disprove their complete implementation.')
    p('Jung et al. [2] classify advance bandwidth queries and compare path-selection policies. Their discussion includes BFS on bandwidth-feasible subgraphs and a widest feasible route with a bounded number of hops obtained through restricted Bellman–Ford relaxation. This is direct precedent for combining hop limits and bottleneck routing. The present study instead optimizes the finish of a specified volume across event windows and exposes correctness checks, raw timings, and allocation scope for that integrated task.')
    p('Wang and Crowcroft [3] separate bandwidth feasibility from an additive path constraint by removing insufficient-bandwidth edges and then finding a shortest path. Setting every surviving edge length to one yields the feasibility test used by the threshold/BFS comparator here. Binary search over distinct supported rates selects the largest feasible threshold. Bellman’s routing formulation [4] supplies the repeated-relaxation structure underlying the alternative hop-layer computation.')
    p('Together, these studies motivate an explicit exact formulation and a reproducible comparison for one fixed-path reservation model. The experiment separates path-search strategy from window handling and measures the cost of a route-length restriction. Its baseline removes the active hop restriction from the same DP implementation, so differences in accepted requests can be attributed to that restriction within the experiment.')

    h('III Reservation Model')
    h('A Inputs and objective',2)
    p('Let G = (V, E) be a directed graph with n vertices and m edges. Edge e has a known nonnegative residual capacity b<sub>e</sub>(t), piecewise constant over a finite horizon. A request gives distinct endpoints s and d, positive data volume D, positive maximum rate M<sub>max</sub>, earliest start t<sub>E</sub>, latest finish t<sub>L</sub>, and integer hop limit H ≥ 1. A hop means one directed edge. Capacities describe rates, and times and volumes use consistent abstract units.')
    p('A solution is a route P, rate M, start t<sub>s</sub>, and finish t<sub>e</sub>. The optimization problem is')
    x.equation([sub('min','P,M,tₛ,tₑ'),' ',sub('t','e'),',   0 < M ≤ ',sub('M','max'),',   |P| ≤ H'],r'\min_{P,M,t_s,t_e}t_e,\quad 0<M\leq M_{max},\quad |P|\leq H',1)
    x.equation([sub('t','E'),' ≤ ',sub('t','s'),' < ',sub('t','e'),' ≤ ',sub('t','L'),',   M(',sub('t','e'),' − ',sub('t','s'),') = D'],r't_E\leq t_s<t_e\leq t_L,\quad M(t_e-t_s)=D',2)
    x.equation(['M ≤ ',sub('b','e'),'(t),   ∀e ∈ P,  ∀t ∈ [',sub('t','s'),',',sub('t','e'),')'],r'M\leq b_e(t),\quad\forall e\in P,\ \forall t\in[t_s,t_e)',3)
    p('If no such reservation exists, the solver returns INFEASIBLE. Existing bookings remain fixed. No capacity is consumed by testing a request. Capacity is reserved on the half-open interval [t<sub>s</sub>, t<sub>e</sub>), so a transfer may finish exactly at a capacity drop without requiring the lower capacity after that instant. Propagation and setup delays, uncertain bandwidth, shared capacity between opposite directions, and joint optimization of newly arriving requests are excluded.')
    h('B A concrete example',2)
    x.figure('example.png','Fig. 1. Original project network. Only s → a changes: its rate is 4 on [0,2) and 8 on [2,10). Other directed edges have rate 10.')
    p('In Fig. 1, use D = 24, M<sub>max</sub> = 10, and horizon [0,10]. With H = 2, the valid route s → a → d can start at 0 with rate 4 and finish at 6, or wait until 2, use rate 8, and finish at 5. The latter is optimal. The route s → b → a → d has rate 10 and finish 12/5 from start 0, but requires three edges. Rejecting that one route does not reveal the valid two-edge reservation. All vertices are reachable from s within two edges, which also illustrates why vertex reachability alone is insufficient.')
    h('C Event representation',2)
    p('Collect both request bounds and all capacity-change times inside them into a strictly increasing sequence t<sub>0</sub>, …, t<sub>K</sub>. There are K elementary intervals and K + 1 boundaries. Write b<sub>e</sub>[k] for the capacity on [t<sub>k</sub>, t<sub>k+1</sub>). The search uses these exact events; the finish may be fractional and need not equal an event. The prototype accepts integer inputs and represents completion arithmetic exactly with Fraction [6].')

    h('IV Exact Search Methods')
    h('A Reduce each window to static capacities',2)
    p('For each i < j, consider the window [t<sub>i</sub>,t<sub>j</sub>) and replace every edge rate by its minimum over the window, capped at the request maximum:')
    x.equation([sub('c′','e'),'(i,j) = min{',sub('M','max'),', ',sub('min','i ≤ k < j'),' ',sub('b','e'),'[k]}'],r"c'_e(i,j)=\min\{M_{max},\min_{i\leq k<j}b_e[k]\}",4)
    p('Any path with bottleneck B in this static graph supports rate B throughout the window. Its candidate finish is t<sub>i</sub> + D/B. It is feasible only when B > 0 and that finish is no later than t<sub>j</sub>. Because the finish decreases as the rate increases, the largest bottleneck satisfying the hop limit is sufficient for that window. A slower rate cannot improve its completion time.')
    h('B Hop layer dynamic programming',2)
    p('Set H′ = min(H,n − 1). For the current capped capacities, W[h,v] is the largest bottleneck of an exactly h-edge walk from s to v. Zero denotes an unreachable state. Initialize W[0,s] = M<sub>max</sub> and W[0,v] = 0 for v ≠ s. For h ≥ 1,')
    x.equation(['W[h,v] = ',sub('max','u'),' min{W[h−1,u],',sub('c′','(u,v)'),'}'],r"W[h,v]=\max_u\min\{W[h-1,u],c'_{(u,v)}\}",5)
    p('The maximum is over predecessors u with (u,v) ∈ E; an empty maximum is zero. Take the maximum destination value over layers 1 through H′ and retain its layer index. Separate previous and current arrays prevent using extra edges within a layer. Predecessors indexed by layer and vertex recover the selected walk. Cycle removal produces a path with no more edges and no smaller bottleneck. Ties retain the first optimum; equality of returned routes between methods is unnecessary.')
    x.algorithm('Algorithm 1 Event-window earliest completion',
                'Inputs G, interval capacities, request s d D H Mmax and events t',[
        'best ← NONE; H′ ← min(H,n−1)',
        'for i = 0,…,K−1:',
        '  if best exists and t[i]+D/Mmax ≥ best.finish: break',
        '  c[e] ← Mmax for every edge e',
        '  for j = i+1,…,K:',
        '    c[e] ← min(c[e],b[e,j−1]) for every edge e',
        '    (B,P) ← HopLayers(G,c,s,d,H′,Mmax)',
        '    if B = 0: break',
        '    f ← t[i]+D/B',
        '    if f ≤ t[j]:',
        '      if best is NONE or f < best.finish:',
        '        best ← (P,B,t[i],f)',
        '      break',
        '    if best exists and f ≥ best.finish: break',
        'return best, or INFEASIBLE if best is NONE'])
    x.algorithm('Algorithm 2 HopLayers',
                'Inputs G, capped edge capacities c, s, d, H′ and Mmax',[
        'prev[s] ← Mmax; prev[v≠s] ← 0; B ← 0',
        'pred ← NONE for all layers and vertices',
        'for h = 1,…,H′:',
        '  curr[v] ← 0 for every vertex v',
        '  for each edge (u,v) with prev[u]>0 and c[u,v]>0:',
        '    z ← min(prev[u],c[u,v])',
        '    if z > curr[v]:',
        '      curr[v] ← z; pred[h,v] ← u',
        '  if curr[d] > B: B ← curr[d]; h* ← h',
        '  if B = Mmax or every curr value is zero: break',
        '  prev ← curr',
        'if B = 0: return (0,NONE)',
        'recover P from (h*,d) through pred; erase cycles',
        'return (B,P)'])
    h('C Threshold search with BFS',2)
    p('The comparator uses the same windows and capped rates but a different path search. Collect distinct positive edge rates. For a threshold r, retain edges with capacity at least r and run BFS from s, expanding at most H′ levels. BFS finds a path with the fewest edges in that subgraph [5]. The threshold is feasible exactly when d is reached within H′ edges. Feasibility is monotone as r decreases, so binary search returns the largest feasible rate and a supporting path.')
    p('An optimum positive bottleneck must be one of the capped edge values, making this finite threshold search exact. Both constrained methods use the same pruning. Their agreement therefore checks different path-search procedures but cannot independently validate the shared time-window reduction; the separate oracle in Section VI addresses that implementation risk.')
    h('D Relaxed baseline',2)
    p('The unconstrained baseline U uses the same DP solver with H = n − 1. A walk can shed cycles without decreasing its bottleneck, so this bound removes the active hop restriction. Every constrained feasible reservation is also feasible for U, and U finishes no later on jointly accepted requests. This baseline measures the cost of the restriction. It is not a reconstruction of the Java reservation service in [1], nor an external performance baseline.')

    h('V Correctness and Complexity')
    h('A Exactness of the hop layers',2)
    p('<b>Lemma 1.</b> Equation (5) gives the largest capped bottleneck of every reachable exactly h-edge walk. The claim holds at h = 0 by initialization. Every h-edge walk ends in an edge (u,v) preceded by an (h − 1)-edge walk. Its bottleneck is the smaller of the prefix bottleneck and the final-edge capacity. Maximizing that value over all predecessors gives the recurrence, proving the claim by induction. Conversely, every positive update appends an actual edge to a represented prefix.')
    p('The maximum destination label over the permitted layers optimizes the bottleneck with at most H′ edges. Removing a repeated-vertex cycle from a recovered walk retains a valid s-to-d route, reduces hops, and cannot reduce its minimum edge rate. A simple route has at most n − 1 edges. Therefore restricting H to H′ loses no feasible optimum, and early termination on a label equal to M<sub>max</sub> is safe because no allowed rate can exceed that cap.')
    h('B Completeness of event windows',2)
    p('<b>Lemma 2.</b> Some optimal reservation starts at an event boundary. Take any feasible reservation with start a inside [t<sub>i</sub>,t<sub>i+1</sub>) and duration δ. Shift the whole transfer left to t<sub>i</sub>, preserving route, rate, and duration. The newly included prefix lies in the same constant-capacity elementary interval as a; any overlap with the old reservation was already feasible. Removing the old suffix cannot hurt. The shifted reservation remains feasible and finishes no later, whether or not the new finish precedes a.')
    p('<b>Lemma 3.</b> An enumerated window supports a candidate no worse than that shifted reservation. Let f′ = t<sub>i</sub> + δ and let t<sub>j</sub> be the first boundary at or after f′. Extending the capacity check from f′ to t<sub>j</sub> crosses no capacity change. If f′ is itself a boundary, there is no extension. Thus the original route and rate remain supported over [t<sub>i</sub>,t<sub>j</sub>). The maximum capped bottleneck B for that window is at least the original rate, so t<sub>i</sub> + D/B ≤ f′ ≤ t<sub>j</sub>.')
    p('<b>Theorem.</b> Without pruning, the event-window algorithm returns an earliest feasible reservation or correctly reports infeasibility. Lemmas 2 and 3 ensure that enumeration contains a candidate no later than any feasible reservation. Lemma 1 or the threshold test finds its best permitted rate. Every accepted candidate lies within a window whose edge minima support its complete transfer, so it is feasible. These two directions establish optimality. Half-open intervals cover exact deadline and capacity-drop finishes; ties need not produce the same route.')
    h('C Safe pruning',2)
    p('For one start event, extending the window cannot increase any edge minimum or the best permitted bottleneck. Candidate duration therefore cannot decrease. After the first feasible window for that start, a later window cannot improve its finish. If the current window has no positive route, a larger one cannot restore one. If its candidate finish already fails to improve best, later windows also fail. Finally, t<sub>i</sub> + D/M<sub>max</sub> is a lower bound on completion for that and every later start. These monotonic facts justify every break in Algorithm 1. They preserve optimality rather than approximate the search.')
    h('D Search and storage bounds',2)
    p('There are K(K + 1)/2 windows before pruning. Updating their edge minima costs O(m) per extension. Hop layers, predecessor allocation, and recovery cost O(H′(n + m)) per window. The DP search therefore uses O(K²H′(n + m)) operations in the worst case. Pruning does not improve this upper bound. With q ≤ m distinct positive capped edge values, threshold sorting and binary-search BFS together cost O((n + m) log(q + 2)) per window.')
    p('DP working storage is O(H′n + n + m), including predecessors, rolling labels, and window minima. Adding the supplied interval matrix and events gives O(Km + K + H′n + n + m). Threshold/BFS working storage is O(n + m), in addition to the same input representation. Sorting and sweeping A raw change records adds O(A log(A + 1) + K(m + 1)) preprocessing. These are operation and storage bounds; exact rational comparisons additionally depend on integer bit lengths. Observed Python allocation constants need not follow the asymptotic ordering on small instances.')

    h('VI Evaluation Methodology')
    h('A Workloads and experimental factors',2)
    p('The completed study changes one factor at a time from n = 50, mean physical degree 4, background target R = 25, volume D = 200, and H = 4. Table I retains every planned range. Defaults count once, giving eleven distinct settings rather than a factorial product. Every setting uses seeds 0–9 and twenty distinct ordered endpoint pairs per seed, for 2,200 setting/request combinations. The methods receive identical frozen schedules and requests; only U relaxes H.')
    x.table('TABLE I  FACTOR RANGES AND DEFAULTS', ['Factor','Values','Default'],[
        ['Vertices n','20, 50, 100','50'],
        ['Mean physical degree','4, 8','4'],
        ['Background target R','0, 25, 100','25'],
        ['Volume D','50, 200, 500','200'],
        ['Hop limit H','2, 4, 6, n − 1','4'],
    ],[1.33,1.42,.75])
    p('For each topology seed, a connected random physical graph is constructed by first connecting each new vertex to an earlier vertex and then adding unique links to the requested mean degree. Each link becomes two directed edges with equal initial capacity drawn from {10,20,40}; the directions have separate reservable capacity. Shared links retain the same initial capacity in the degree comparison. All requests use horizon [0,100] and M<sub>max</sub> = 20.')
    p('A background proposal chooses distinct endpoints, start time in 0–89, duration in {10,20,30} clipped at 100, and rate in {5,10,20}. A booking is accepted only after finding a path supporting that rate throughout the entire proposed interval. Generation permits at most max(100,50R) proposals and records attempts and realized load. All targets were reached. The R = 0,25,100 settings use nested bookings. Hop and volume sweeps reuse the default schedules and endpoint pairs. Overall, the archive contains 40 physical graphs and 60 distinct schedules.')
    p('Separate seeded random streams govern topology, per-link initial capacity, booking proposals, and endpoints. The generator uses an integer-time dense representation to maintain background bookings, whose events are integers. The solver receives a compressed event representation and computes fractional finishes exactly. Independent reconstruction checks that the compressed capacities match the original physical capacities minus accepted bookings, with no negative residuals or overbooking. Test requests are evaluated separately and never committed.')
    h('B Correctness checks',2)
    p('The constrained solvers pass 16 targeted cases covering the original example, exact boundary completion, rate caps, disconnection, zero capacity, ties, cycles, outages, and shifted horizons. They also agree with an independent exhaustive oracle on all 500 random cases on 4–8 vertices; 144 cases are feasible. The oracle enumerates simple paths and positive candidate rates, then scans maximal supporting time runs. It does not reuse event-window enumeration or hop-layer labels.')
    p('Seven pipeline tests include 45 further cases comparing the refined methods, the original unpruned solver, and pruning disabled. Additional small tests pass 400 monotonicity/lower-bound assertions, three cycle cases, and four invalid-input checks. For the full archive, an independent audit reconstructs all 60 schedules, checks all 6,600 records and 6,213 accepted reservations against original schedules, and passes 4,400 agreement/lower-bound assertions, 1,000 paired hop/volume assertions, and 400 nested-load assertions. No violation remains. These checks complement the proof and are not a claim of exhaustive testing on arbitrary large inputs.')
    h('C Measurements and metrics',2)
    p('The recorded run used CPython 3.12.14, Linux x86-64, and an Intel Xeon Platinum 8573C virtual CPU, with one process. These are ChatGPT workspace measurements rather than measurements from the student’s laptop. Each method receives one warm-up, three interleaved timed calls, and one separate warmed allocation call per query. Method order rotates across seed, query, and repeat. Runtime uses the median of the three calls, with perf_counter_ns as the clock. Across the study there are 19,800 timed calls and 6,600 separate allocation calls.')
    p('Generation, normalization, input audits, and memory tracing are outside the timed region. Window updates, method-specific structures, path search, reconstruction, and exact arithmetic are inside. Memory uses a fresh tracemalloc session [7] around the separate solver call, reporting its peak additional traced Python allocations in KiB. Inputs are already allocated. This metric excludes input storage and is neither process RSS nor total RAM. The BFS implementation constructs adjacency inside the measured call; reusing it could change both comparisons.')
    p('Acceptance uses all 200 requests per setting. For jointly accepted requests, define elapsed completion C = t<sub>e</sub> − t<sub>E</sub> and penalty')
    x.equation(['Δ = 100 ',frac([sub('C','H'),' − ',sub('C','U')],sub('C','U')),' %'],r'\Delta=100(C_H-C_U)/C_U\ \%',6)
    p('Rejections are counted separately and never assigned zero penalty. Runtime and allocation summaries include feasible and infeasible queries. Selected rate, hop count, and completion summaries are conditional on acceptance. The hop comparison additionally uses the same 71 requests accepted at every tested H, avoiding changes in the accepted subset.')
    p('For runtime uncertainty, compute DP/BFS ratios for matched queries and take their median within each seed. Bootstrap the median of those ten seed summaries using 5,000 whole-seed resamples with seed 7301, following the resampling principle in [8]. The percentile intervals are exploratory with ten clusters. Timing repeats are not independent requests, and eleven comparisons do not establish a universal or multiplicity-adjusted superiority claim. A short timing pilot estimated cost before the full run; it did not remove settings or seeds.')

    h('VII Results')
    h('A Exactness and the cost of limiting hops',2)
    p('DP and threshold/BFS have identical acceptance and optimum finish on every one of the 2,200 cases. Table II reports all eleven settings, each with 200 queries. Its paired completion-penalty denominator equals the DP/BFS accepted count because U accepts every query they accept. At the default, the constrained methods accept 194 queries while U accepts 200. Median penalty is 0%, mean penalty is 30.1%, and maximum penalty is 490%. The median alone conceals a substantial tail among accepted queries.')
    p('Acceptance increases from 71/200 at H = 2 to 194/200 at H = 4 and 200/200 at H = 6. Fig. 2 separates this admission effect from completion on the fixed accepted cohort. The same 71 queries have mean finishes of 15.92, 11.74, 10.99, and 10.99 at H = 2,4,6,49. Their median finish is 10 in every setting, again showing why a median alone is insufficient. Equality at H = 6 and 49 describes this sample and does not establish six hops as generally sufficient.')
    p('At n = 100, constrained acceptance falls to 171/200 while U still accepts 200, giving a paired mean penalty of 41.6%. Increasing mean degree to 8 yields 200/200 acceptance and zero completion penalty in this sample. Higher connectivity offers more alternatives within the same hop budget. The volume-500 setting has 191 constrained acceptances and 199 for U: some requests cannot meet the horizon even after the hop restriction is relaxed.')
    labels=[('default','Default'),('nodes_20','n = 20'),('nodes_100','n = 100'),
            ('degree_8','Degree = 8'),('background_0','R = 0'),('background_100','R = 100'),
            ('volume_50','D = 50'),('volume_500','D = 500'),('hops_2','H = 2'),
            ('hops_6','H = 6'),('hops_unbounded','H = 49')]
    rows=[]
    for name,label in labels:
        a=by[name,'dp'];u=by[name,'unconstrained']
        rows.append([label,str(a['accepted']),str(u['accepted']),f"{a['mean_penalty_percent']:.1f}"])
    x.table('TABLE II  ACCEPTANCE AND PAIRED COMPLETION PENALTY',
            ['Setting','DP/BFS accepted','U accepted','Mean Δ %'],rows,[1.0,.86,.79,.85])
    x.figure('hop_effect.png','Fig. 2. Hop-limit effects. Acceptance uses all 200 matched requests. Mean finish uses the same 71 requests accepted at every H. Finishes equal elapsed completion because tE = 0.')
    h('B Runtime and additional allocations',2)
    p('Threshold/BFS has lower median runtime in all eleven settings (Table III). At the default, DP takes 0.243 ms with IQR 0.108–0.502 ms; BFS takes 0.128 ms with IQR 0.076–0.238 ms. The median seed-level paired runtime ratio is 1.67, with exploratory 95% bootstrap interval 1.60–1.97 (Fig. 3). This paired statistic differs from dividing the two aggregate medians. All runtime summaries include rejected queries as well as accepted ones.')
    rows=[]
    for name,label in labels:
        a=by[name,'dp'];b=by[name,'bfs']
        rows.append([label,f"{a['median_ms']:.3f}",f"{b['median_ms']:.3f}",
                     f"{a['median_peak_KiB']:.1f}",f"{b['median_peak_KiB']:.1f}"])
    x.table('TABLE III  MEDIAN RUNTIME AND SEPARATE PEAK ALLOCATIONS',
            ['Setting','DP ms','BFS ms','DP KiB','BFS KiB'],rows,[1.0,.625,.625,.625,.625])
    x.figure('runtime_ratio.png','Fig. 3. Paired DP/BFS runtime ratios. Points are medians of ten seed summaries; bars are exploratory 95% whole-seed bootstrap intervals. Values above 1 favor BFS.')
    p('DP has lower median additional traced heap in all settings. At the default the values are approximately 6.0 KiB for DP and 21.5 KiB for BFS. The difference is about the measured implementation: the adjacency representation is rebuilt by BFS, and the rate cap and early stopping keep many DP layers small or unallocated. It does not contradict the larger worst-case predecessor-storage bound for DP, and it cannot be interpreted as total-memory superiority.')
    h('C Why a tighter bound can take longer',2)
    p('The H = 2 setting takes longer than H = 4 or H = 6 even though it permits fewer DP layers. Untimed diagnostics over the same 200 queries find median examined-window counts of 37,5,3,3 at H = 2,4,6,49. Tight limits often prevent a good early route, delaying pruning and requiring more windows. A per-window complexity argument alone therefore does not predict the complete search time.')
    p('Increasing background targets from 0 to 25 to 100 changes K from 1 to 34–45 to 80–90 while also reducing available capacity. Runtime rises, but this sweep mixes event count, congestion, feasibility, and pruning. It is not an isolated experiment on K and does not demonstrate an empirical quadratic law. The worst-case bound follows from the analysis, independently of these measurements.')

    h('VIII Discussion and Limitations')
    p('The results answer RQ1 through complementary forms of evidence: a proof for the stated mathematical model, agreement with a different small-instance oracle, and audits of the recorded large-instance outputs. DP/BFS agreement alone is insufficient because the implementations share window handling and pruning. The oracle’s different path-and-time search and boundary cases reduce the chance that a shared implementation error would go unnoticed. Finite tests still cannot establish correctness beyond the assumptions in the proof.')
    p('For RQ2, the paired hop sweep demonstrates both rejected requests and increased completion among a fixed accepted cohort. It measures individual-request feasibility over frozen schedules, not the acceptance of a stream whose earlier choices change later capacity. No claim is made that maximizing each transfer’s immediate rate maximizes long-run network utilization. That question requires an admission policy and a separate sequential study.')
    p('For RQ3, the limited set of positive capped capacities, {5,10,15,20}, makes threshold search inexpensive. The benchmark does not cover continuously varying or highly diverse rate levels, very large graphs, or adversarial event schedules. The ten seeds and synthetic connected graphs provide reproducible coverage rather than a representative operational traffic sample. Shared virtual-CPU scheduling, Python object allocation, garbage collection, and rational arithmetic also affect small runtime measurements.')
    p('Preprocessing and memory scope are material comparison choices. BFS constructs adjacency during a call, whereas the archived capacity matrix already exists for both methods. A common cached representation could narrow the allocation and runtime differences. Conversely, tracemalloc excludes those already allocated inputs, whose storage grows with K and m. Production provisioning would also include signaling, setup, propagation, capacity uncertainty, cancellation, and concurrency costs absent from the model.')
    p('The most useful extensions follow from these specific limitations: vary the number of distinct rate levels, compare shared preprocessing, isolate K while controlling load, and test recognized topology or traffic traces. These would examine generality rather than repair an unresolved discrepancy in the completed matrix. The present data do not justify a novel-routing claim, a universal memory advantage, or a production scalability guarantee. Instructor feedback should determine which extension best fits the final course-paper claims.')

    h('IX Conclusion')
    p('This study integrates explicit hop enforcement with event-window search for earliest completion of a fixed-volume advance reservation. Hop-layer DP and threshold/BFS are exact under the fixed-path, constant-rate model, with boundary-aware reasoning and safe pruning. The full eleven-setting study retains ten seeds and twenty queries per setting and seed. Both constrained methods agree on every case, supported by independent small-instance and archive checks. Hop limits can reject feasible unconstrained requests and increase completion time even when the median penalty is zero. BFS has lower median runtime in all tested settings, while DP allocates less additional traced heap in this implementation. The defensible result is a reproducible comparison of exact methods and the cost of the hop constraint, with broader performance conclusions left to targeted further evaluation.')

    h('Code and Data Availability')
    p('The private project repository [9] contains the source, tests, protocol, archived bookings, exact rational answers, raw timing repeats, allocation peaks, summaries, and independent verification. The study is identified by commit '+STUDY_COMMIT[:12]+' and directory results/full_2026-11-14. The manifest records the four exact source SHA-256 hashes and environment. Reproduction commands are in the README and experiment guide. Recomputed exact outcomes should agree; clock times may vary. The earlier pilot is retained separately, and neither that pilot nor the paper figures replace any full-study setting.')

    # Balance the closing material across the two final-page columns.
    closing=x.doc.add_paragraph()
    closing.paragraph_format.space_before=Pt(0)
    closing.paragraph_format.space_after=Pt(0)
    closing.paragraph_format.line_spacing=Pt(1)
    font(closing.add_run(),1)
    closing.runs[0].add_break(WD_BREAK.COLUMN)
    h('AI Assistance Statement')
    p('I used ChatGPT to assist with algorithm explanation and refinement, implementation, experiment execution, verification, analysis, documentation, literature checking, and drafting. Measurements were executed in its workspace on November 14, 2026. This first paper draft uses those saved results and adds no new measured experiment. I remain responsible for reviewing the source and cited work, understanding and defending the reasoning, checking the draft, and following the instructor’s AI-use permissions. No student-local rerun, instructor approval, or independent human verification is claimed.')

    h('References')
    refs=[
        '[1] M. Balman, E. Chaniotakis, A. Shoshani, and A. Sim, “A flexible reservation algorithm for advance network provisioning,” in Proc. 2010 Int. Conf. High Performance Computing, Networking, Storage and Analysis, New Orleans, LA, USA, 2010, pp. 1–11, doi: 10.1109/SC.2010.4.',
        '[2] E.-S. Jung, Y. Li, S. Ranka, and S. Sahni, “An evaluation of in-advance bandwidth scheduling algorithms for connection-oriented networks,” in Proc. Int. Symp. Parallel Architectures, Algorithms, and Networks, 2008, pp. 133–138, doi: 10.1109/I-SPAN.2008.34.',
        '[3] Z. Wang and J. Crowcroft, “Quality-of-service routing for supporting multimedia applications,” IEEE J. Sel. Areas Commun., vol. 14, no. 7, pp. 1228–1234, Sep. 1996, doi: 10.1109/49.536364.',
        '[4] R. Bellman, “On a routing problem,” Quart. Appl. Math., vol. 16, no. 1, pp. 87–90, Apr. 1958, doi: 10.1090/qam/102435.',
        '[5] E. Demaine, J. Ku, and J. Solomon, “Lecture 9: Breadth-first search,” 6.006 Introduction to Algorithms, MIT OpenCourseWare, Spring 2020. Accessed: Nov. 14, 2026. [Online]. Available: https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/resources/mit6_006s20_lec9/',
        '[6] Python Software Foundation, “fractions—Rational numbers,” Python 3.12 Documentation. Accessed: Nov. 14, 2026. [Online]. Available: https://docs.python.org/3.12/library/fractions.html',
        '[7] Python Software Foundation, “tracemalloc—Trace memory allocations,” Python 3.12 Documentation. Accessed: Nov. 14, 2026. [Online]. Available: https://docs.python.org/3.12/library/tracemalloc.html',
        '[8] B. Efron, “Bootstrap methods: Another look at the jackknife,” Ann. Statist., vol. 7, no. 1, pp. 1–26, Jan. 1979, doi: 10.1214/aos/1176344552.',
        '[9] C. Mmojekwu, “CSC500 reservation prototype and full evaluation,” GitHub, commit 52f6f7c31562c1ba3ba8f08e76c0143593fc969c, 2026. Private repository. [Online]. Available: https://github.com/CyrilScript/CSC500/tree/52f6f7c31562c1ba3ba8f08e76c0143593fc969c',
    ]
    for ref in refs:
        q=p(ref,indent=False,size=8)
        q.alignment=WD_ALIGN_PARAGRAPH.LEFT
        q.paragraph_format.left_indent=Inches(.18)
        q.paragraph_format.first_line_indent=Inches(-.18)
        q.paragraph_format.space_after=Pt(4)
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    x.doc.save(output)
    md='\n'.join(x.md)
    (ROOT/'reports/research_paper_draft.md').write_text(md,encoding='utf-8')
    print(json.dumps({'output':str(output),'words':len(re.findall(r'\b\S+\b',md)),
                      'source_commit':STUDY_COMMIT,'study_cases':2200,
                      'new_experiments':False}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default='generated/CSC500_Research_Paper_Draft_Cyril_Mmojekwu.docx')
    build(parser.parse_args().output)
