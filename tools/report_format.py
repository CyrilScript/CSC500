"""Shared Word formatting and native equation helpers for Report 2."""
from pathlib import Path
from copy import deepcopy
import json,re,hashlib,zipfile,html
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH,WD_COLOR_INDEX
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle,FancyArrowPatch

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'reports'/'assets'
WORK.mkdir(parents=True,exist_ok=True)

# The same four directed edges and layout used in Report 1.
fig,ax=plt.subplots(figsize=(6.8,1.12),dpi=280)
pos={'s':(.3,.10),'b':(1.9,.72),'a':(4,.10),'d':(6.3,.10)}
for u,v,label,xy in [('s','b','10',(1.0,.68)),('b','a','10',(3.05,.62)),('s','a','4 → 8',(2.12,-.12)),('a','d','10',(5.15,.36))]:
    ax.add_patch(FancyArrowPatch(pos[u],pos[v],arrowstyle='-|>',mutation_scale=12,
        shrinkA=13,shrinkB=13,linewidth=1.2,color='black'))
    ax.text(*xy,label,ha='center',va='center',fontsize=11,family='DejaVu Serif')
for name,(x,y) in pos.items():
    ax.add_patch(Circle((x,y),.155,facecolor='white',edgecolor='black',linewidth=1.15))
    ax.text(x,y,name,ha='center',va='center',fontsize=12,family='DejaVu Serif')
ax.set(xlim=(0,6.65),ylim=(-.25,1.0));ax.set_aspect('equal');ax.axis('off')
fig.subplots_adjust(0,0,1,1); fig.savefig(WORK/'graph.png',transparent=False,bbox_inches='tight',pad_inches=.01);plt.close(fig)

doc=Document();sec=doc.sections[0]
sec.page_width=Inches(8.5);sec.page_height=Inches(11)
sec.top_margin=Inches(.72);sec.bottom_margin=Inches(.72)
sec.left_margin=Inches(.82);sec.right_margin=Inches(.82)
sec.header_distance=Inches(.25);sec.footer_distance=Inches(.3)
for name in ['Normal','Title','Subtitle','Heading 1','Heading 2','Heading 3','Caption']:
    sty=doc.styles[name];sty.font.name='Times New Roman';sty.font.size=Pt(11);sty.font.color.rgb=RGBColor(0,0,0)
    sty._element.get_or_add_rPr().rFonts.set(qn('w:ascii'),'Times New Roman')
    sty._element.rPr.rFonts.set(qn('w:hAnsi'),'Times New Roman')
    pf=sty.paragraph_format;pf.line_spacing=1;pf.space_before=Pt(0);pf.space_after=Pt(4)
    sty.font.underline=False
doc.styles['Title'].font.size=Pt(14);doc.styles['Title'].font.bold=True
doc.styles['Title'].paragraph_format.space_after=Pt(5)
for name in ['Heading 1','Heading 2','Heading 3']:
    doc.styles[name].font.bold=True
    doc.styles[name].paragraph_format.space_before=Pt(6)
    doc.styles[name].paragraph_format.space_after=Pt(4)
    doc.styles[name].paragraph_format.keep_with_next=True
doc.styles['Caption'].font.italic=True
doc.styles['Caption'].font.bold=False
doc.styles['Caption'].paragraph_format.space_after=Pt(4)
for sty in doc.styles:
    for border in list(sty._element.xpath('.//w:pBdr')):
        border.getparent().remove(border)
doc.core_properties.title='Earliest Completion Network Reservation with a Maximum Hop Constraint'
doc.core_properties.subject='CSC 500 Research Progress Report 2'
doc.core_properties.author='Cyril Mmojekwu'
doc.core_properties.keywords='advance reservation; hop constraint; dynamic programming; evaluation'
doc.core_properties.comments=''

def rich(p,text):
    state={'bold':None,'italic':None,'subscript':None,'superscript':None}
    keys={'b':'bold','i':'italic','sub':'subscript','sup':'superscript'}
    for part in re.split(r'(<\/?(?:b|i|sub|sup)>)',text):
        if part.startswith('<') and part.endswith('>'):
            end=part.startswith('</');tag=part.strip('</>');state[keys[tag]]=None if end else True
        elif part:
            run=p.add_run(html.unescape(part));run.font.name='Times New Roman'
            run.font.bold=state['bold'];run.font.italic=state['italic']
            if state['subscript']:run.font.subscript=True
            elif state['superscript']:run.font.superscript=True
    return p

def p(text='',style=None,after=4,before=0):
    x=doc.add_paragraph(style=style);rich(x,text)
    x.paragraph_format.space_after=Pt(after);x.paragraph_format.space_before=Pt(before)
    return x
def h(text,level=1):return p(text,'Heading '+str(level),after=4)
def page():doc.add_page_break()
def code(lines):
    for line in lines:
        x=p(line,after=0);x.paragraph_format.keep_with_next=False
        x.paragraph_format.left_indent=Inches(.10)
def table(headers,rows,widths):
    t=doc.add_table(rows=1,cols=len(headers));t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
    for c,w in zip(t.columns,widths):c.width=Inches(w)
    pr=t._tbl.tblPr
    borders=OxmlElement('w:tblBorders')
    for side in ['top','left','bottom','right','insideH','insideV']:
        e=OxmlElement('w:'+side);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'5');e.set(qn('w:color'),'D9D9D9');borders.append(e)
    pr.append(borders)
    mar=OxmlElement('w:tblCellMar')
    for side,val in [('top','55'),('bottom','55'),('left','75'),('right','75')]:
        e=OxmlElement('w:'+side);e.set(qn('w:w'),val);e.set(qn('w:type'),'dxa');mar.append(e)
    pr.append(mar)
    for ri,values in enumerate([headers]+rows):
        cells=t.rows[0].cells if ri==0 else t.add_row().cells
        for ci,(c,txt) in enumerate(zip(cells,values)):
            c.width=Inches(widths[ci]);c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            pp=c.paragraphs[0];pp.paragraph_format.space_after=Pt(0);pp.paragraph_format.line_spacing=1
            rich(pp,str(txt))
            if ri==0:
                for run in pp.runs:run.bold=True
                sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'EDEDED');c._tc.get_or_add_tcPr().append(sh)
            if ci>0 and len(str(txt))<24:pp.alignment=WD_ALIGN_PARAGRAPH.CENTER
        trpr=t.rows[ri]._tr.get_or_add_trPr()
        nosplit=OxmlElement('w:cantSplit');trpr.append(nosplit)
        if ri==0:trpr.append(OxmlElement('w:tblHeader'))
    p('',after=2)
    return t

# Native editable Word equations.
def mr(text):
    x=OxmlElement('m:r');pr=OxmlElement('m:rPr');sty=OxmlElement('m:sty');sty.set(qn('m:val'),'p');pr.append(sty);x.append(pr)
    rr=OxmlElement('w:rPr');size=OxmlElement('w:sz');size.set(qn('w:val'),'22');rr.append(size);x.append(rr)
    t=OxmlElement('m:t');t.set(qn('xml:space'),'preserve');t.text=str(text);x.append(t);return x
def element(name,content):
    el=OxmlElement(name)
    if isinstance(content,str):el.append(mr(content))
    elif isinstance(content,list):
        for c in content:el.append(c)
    else:el.append(content)
    return el
def sub(base,index):
    el=OxmlElement('m:sSub');el.append(element('m:e',base));el.append(element('m:sub',index));return el
def sup(base,index):
    el=OxmlElement('m:sSup');el.append(element('m:e',base));el.append(element('m:sup',index));return el
def frac(num,den):
    el=OxmlElement('m:f');el.append(element('m:num',num));el.append(element('m:den',den));return el
def mathline(parts):
    pp=doc.add_paragraph();pp.paragraph_format.space_after=Pt(4);pp.paragraph_format.line_spacing=1
    om=OxmlElement('m:oMath')
    for it in parts:om.append(mr(it) if isinstance(it,str) else it)
    pp._p.append(om);return pp

foot=sec.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.CENTER
rr=foot.add_run();fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');rr._r.addnext(fld)

