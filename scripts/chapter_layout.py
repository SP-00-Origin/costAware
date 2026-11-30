"""Editable Word tables and native charts,with separate vector artwork exports."""
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement,parse_xml
from docx.oxml.ns import qn
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.shared import Inches,Pt,RGBColor
from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE,XL_LEGEND_POSITION,XL_DATA_LABEL_POSITION
from pptx.util import Inches as PInches,Pt as PPt

W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
C='http://schemas.openxmlformats.org/drawingml/2006/chart'
A='http://schemas.openxmlformats.org/drawingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'


def new_document():
    doc=Document()
    section=doc.sections[0]
    section.page_width,section.page_height=Inches(8.27),Inches(11.69)
    section.top_margin=section.bottom_margin=Inches(.8)
    section.left_margin=section.right_margin=Inches(.85)
    for style in doc.styles:
        if style.type in [WD_STYLE_TYPE.PARAGRAPH,WD_STYLE_TYPE.CHARACTER]:
            style.font.name='Times New Roman'
            style.font.color.rgb=RGBColor(0,0,0)
            fonts=style.element.get_or_add_rPr().rFonts
            for key in list(fonts.attrib):
                if 'theme' in key.lower():
                    del fonts.attrib[key]
            for key in ['ascii','hAnsi','eastAsia','cs']:
                fonts.set(qn('w:'+key),'Times New Roman')
    normal=doc.styles['Normal']
    normal.font.size=Pt(11)
    normal.paragraph_format.line_spacing=1.08
    normal.paragraph_format.space_after=Pt(6)
    for name,size in [('Title',22),('Subtitle',14),('Heading 1',14),('Heading 2',12),('Heading 3',11)]:
        doc.styles[name].font.size=Pt(size)
        doc.styles[name].paragraph_format.keep_with_next=True
    for name in ['Caption']:
        doc.styles[name].font.size=Pt(10)
    for node in doc.styles.element.iter(qn('w:color')):
        node.set(qn('w:val'),'000000')
        for key in list(node.attrib):
            if 'theme' in key.lower():
                del node.attrib[key]
    for node in list(doc.styles.element.iter(qn('w:pBdr'))):
        node.getparent().remove(node)
    p=section.footer.paragraphs[0]
    p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    field=OxmlElement('w:fldSimple')
    field.set(qn('w:instr'),'PAGE')
    p._p.append(field)
    return doc


def table(doc,number,title,headers,rows,widths):
    p=doc.add_paragraph(f'Table 1.{number}  {title}','Caption')
    p.paragraph_format.keep_with_next=True
    if number==1:
        p.paragraph_format.page_break_before=True
    t=doc.add_table(rows=1,cols=len(headers))
    t.autofit=False
    t.style='Table Grid'
    for column,width in zip(t.columns,widths):
        column.width=Inches(width)
    for cell,name,width in zip(t.rows[0].cells,headers,widths):
        cell.width=Inches(width)
        cell.text=name
        cell.paragraphs[0].runs[0].bold=True
    repeat=OxmlElement('w:tblHeader')
    t.rows[0]._tr.get_or_add_trPr().append(repeat)
    for values in rows:
        cells=t.add_row().cells
        for cell,value,width in zip(cells,values,widths):
            cell.width=Inches(width)
            cell.text=str(value)
    for row_index,row in enumerate(t.rows):
        pr=row._tr.get_or_add_trPr()
        pr.append(OxmlElement('w:cantSplit'))
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.space_after=Pt(3)
                p.paragraph_format.space_before=Pt(3)
                if row_index<3:
                    p.paragraph_format.keep_with_next=True
                for run in p.runs:
                    run.font.size=Pt(9.5)
                    run.font.color.rgb=RGBColor(0,0,0)
    doc.add_paragraph()
    return t


def chart(doc,number,categories,series,ylabel,caption,folder,percent=False,maximum=None):
    data=CategoryChartData()
    data.categories=categories
    for name,values in series.items():
        data.add_series(name,values)
    presentation=Presentation()
    slide=presentation.slides.add_slide(presentation.slide_layouts[6])
    native=slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED,PInches(0),PInches(0),
                                  PInches(6.5),PInches(3.1),data).chart
    native.has_legend=True
    native.legend.position=XL_LEGEND_POSITION.BOTTOM
    native.legend.include_in_layout=False
    for axis in [native.category_axis,native.value_axis]:
        axis.tick_labels.font.name='Times New Roman'
        axis.tick_labels.font.size=PPt(10)
    native.value_axis.minimum_scale=0
    native.value_axis.has_major_gridlines=False
    if maximum is not None:
        native.value_axis.maximum_scale=maximum
    native.value_axis.tick_labels.number_format='0%' if percent else '0'
    if ylabel.startswith('Passed episodes'):
        native.value_axis.major_unit=1
    native.value_axis.has_title=True
    native.value_axis.axis_title.text_frame.text=ylabel
    native.plots[0].has_data_labels=True
    native.plots[0].data_labels.position=XL_DATA_LABEL_POSITION.OUTSIDE_END
    native.plots[0].data_labels.number_format='0%' if percent else ('0' if ylabel.startswith('Passed episodes') else '0.0')
    native.plots[0].data_labels.font.size=PPt(8)
    xml=deepcopy(native._chartSpace)
    ns={'a':A,'c':C}
    for color in xml.findall('.//a:schemeClr',ns):
        value='FFFFFF' if color.get('val') in ['lt1','lt2','bg1','bg2'] else '000000'
        color.tag='{'+A+'}srgbClr'
        color.attrib.clear()
        color.set('val',value)
    for i,ser in enumerate(xml.findall('.//c:ser',ns)):
        old=ser.find('c:spPr',ns)
        if old is not None:
            ser.remove(old)
        props=etree.Element('{'+C+'}spPr')
        if i<2:
            fill=etree.SubElement(props,'{'+A+'}solidFill')
            etree.SubElement(fill,'{'+A+'}srgbClr',val='000000' if i==0 else 'FFFFFF')
        else:
            fill=etree.SubElement(props,'{'+A+'}pattFill',prst='ltHorz' if i==2 else 'ltDnDiag')
            for name,color in [('fgClr','000000'),('bgClr','FFFFFF')]:
                el=etree.SubElement(fill,'{'+A+'}'+name)
                etree.SubElement(el,'{'+A+'}srgbClr',val=color)
        line=etree.SubElement(props,'{'+A+'}ln',w='12700')
        fill=etree.SubElement(line,'{'+A+'}solidFill')
        etree.SubElement(fill,'{'+A+'}srgbClr',val='000000')
        ser.insert(2,props)
    for node in xml.findall('.//a:defRPr',ns)+xml.findall('.//a:rPr',ns):
        for old in node.findall('a:solidFill',ns):
            node.remove(old)
        fill=etree.SubElement(node,'{'+A+'}solidFill')
        etree.SubElement(fill,'{'+A+'}srgbClr',val='000000')
    workbook=Part(PackURI(f'/word/embeddings/figure_1_{number}.xlsx'),
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',data.xlsx_blob,doc.part.package)
    part=Part(PackURI(f'/word/charts/chart{number}.xml'),
        'application/vnd.openxmlformats-officedocument.drawingml.chart+xml',b'',doc.part.package)
    rid=part.relate_to(workbook,R+'/package')
    external=xml.find('c:externalData',ns)
    external.set('{'+R+'}id',rid)
    part._blob=etree.tostring(xml,xml_declaration=True,encoding='UTF-8',standalone=True)
    crid=doc.part.relate_to(part,R+'/chart')
    drawing=parse_xml(f'<w:drawing xmlns:w="{W}" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="{A}" xmlns:c="{C}" xmlns:r="{R}"><wp:inline><wp:extent cx="{int(Inches(6.5))}" cy="{int(Inches(3.1))}"/><wp:docPr id="{number}" name="Figure 1.{number}" descr="{ylabel}"/><a:graphic><a:graphicData uri="{C}"><c:chart r:id="{crid}"/></a:graphicData></a:graphic></wp:inline></w:drawing>')
    p=doc.add_paragraph()
    p.paragraph_format.keep_with_next=True
    p.add_run()._r.append(drawing)
    p=doc.add_paragraph(f'Figure 1.{number}  {caption}','Caption')
    p.paragraph_format.keep_with_next=False
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    (folder/f'figure_1_{number}_data.json').write_text(json.dumps(dict(categories=categories,series=series,ylabel=ylabel),indent=2))
    (folder/f'figure_1_{number}.xlsx').write_bytes(data.xlsx_blob)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({'font.family':'serif','font.size':10,'text.color':'black','axes.labelcolor':'black'})
    fig,ax=plt.subplots(figsize=(6.5,3.1),layout='constrained')
    x=np.arange(len(categories))
    width=.8/len(series)
    for i,(name,values) in enumerate(series.items()):
        ax.bar(x+(i-(len(series)-1)/2)*width,values,width,label=name,
               color='black' if i==0 else 'white',edgecolor='black',hatch=['','','///','---'][i%4])
    ax.set_xticks(x,categories)
    ax.set_ylabel(ylabel)
    ax.set_ylim(bottom=0,top=maximum)
    if percent:
        from matplotlib.ticker import PercentFormatter
        ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.legend(loc='upper center',bbox_to_anchor=(.5,-.12),ncol=2 if len(series)==4 else len(series),frameon=False)
    for ext in ['svg','pdf']:
        fig.savefig(folder/f'figure_1_{number}.{ext}')
    plt.close(fig)
