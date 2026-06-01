import os
import re
from io import BytesIO
import docx
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn

def set_cell_border(cell, **kwargs):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcBorders = tcPr.first_child_found_in("w:tcBorders")
    if tcBorders is None:
        tcBorders = OxmlElement('w:tcBorders')
        tcPr.append(tcBorders)

    for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        edge_data = kwargs.get(edge)
        if edge_data:
            tag = 'w:{}'.format(edge)
            element = tcBorders.find(qn(tag))
            if element is None:
                element = OxmlElement(tag)
                tcBorders.append(element)
            for key, val in edge_data.items():
                element.set(qn('w:{}'.format(key)), str(val))

def set_cell_margins(cell, top=160, bottom=160, left=200, right=200):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def clean_str(s, prefix=''):
    if not s:
        return ''
    s = str(s).strip()
    if prefix and s.startswith(prefix):
        s = s[len(prefix):].strip()
    return s

def extract_g_value(val):
    match = re.search(r'([\d.]+)\s*g', str(val), re.IGNORECASE)
    return float(match.group(1)) if match else 0.0

def extract_mg_value(val):
    match = re.search(r'([\d.]+)\s*mg', str(val), re.IGNORECASE)
    return float(match.group(1)) if match else 0.0

def generate_word_document(parsed, layout_order, layout_style='vertical'):
    doc = docx.Document()
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11.0)
    section.top_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.left_margin = Inches(2.0)
    section.right_margin = Inches(2.0)
    
    if layout_style == 'horizontal':
        # Split layout using a 1x2 table
        main_table = doc.add_table(rows=1, cols=2)
        main_table.autofit = False
        main_table.columns[0].width = Inches(2.5)
        main_table.columns[1].width = Inches(3.8)
        left_cell = main_table.cell(0, 0)
        right_cell = main_table.cell(0, 1)

    for block in layout_order:
        if block == 'title':
            title_en = parsed.get("title_en", "PRODUCT TITLE")
            title_zh = parsed.get("title_zh", "产品名称")
            # Title is always at the top of the document, outside the split table if horizontal
            if layout_style == 'horizontal':
                p_name = doc.paragraphs[0]
                p_name.insert_paragraph_before('')
                p_name = doc.paragraphs[0]
            else:
                p_name = doc.add_paragraph()
            p_name.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_name.paragraph_format.space_after = Pt(2)
            run_name = p_name.add_run(title_en.upper())
            run_name.font.name = 'Arial Black'
            run_name.font.size = Pt(16)
            run_name.font.bold = True
            
            p_name_zh = p_name.insert_paragraph_before('') if layout_style == 'horizontal' else doc.add_paragraph()
            if layout_style == 'horizontal':
                p_name_zh = doc.paragraphs[1]
                
            p_name_zh.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_name_zh.paragraph_format.space_after = Pt(6)
            run_name_zh = p_name_zh.add_run(title_zh)
            run_name_zh.font.name = 'Microsoft YaHei'
            run_name_zh.font.size = Pt(12)

        elif block == 'nutrition':
        is_supplement = parsed.get('is_supplement', False)
        if is_supplement:
            target_container = right_cell if layout_style == 'horizontal' else doc
            table = target_container.add_table(rows=1, cols=1)
            table.alignment = WD_TABLE_ALIGNMENT.CENTER if layout_style != 'horizontal' else WD_TABLE_ALIGNMENT.RIGHT
            table.autofit = False
            cell = table.cell(0, 0)
            cell.width = Inches(3.8)
            set_cell_border(cell, top={"sz": 24, "val": "single", "color": "000000"}, bottom={"sz": 24, "val": "single", "color": "000000"}, left={"sz": 24, "val": "single", "color": "000000"}, right={"sz": 24, "val": "single", "color": "000000"})
            set_cell_margins(cell, top=160, bottom=160, left=200, right=200)
            p_nf = cell.paragraphs[0]
            p_nf.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_nf.paragraph_format.space_after = Pt(2)
            run_nf = p_nf.add_run("Supplement Facts 补充剂详情")
            run_nf.font.name = 'Arial Black'
            run_nf.font.size = Pt(14)
            run_nf.font.bold = True
            serving_size_val = clean_str(parsed.get('serving_size', '100g'), 'Serving Size:')
            p_serv_size = cell.add_paragraph()
            p_serv_size.paragraph_format.space_after = Pt(2)
            run_size_lbl = p_serv_size.add_run(f"Serving Size {serving_size_val} 份量：{serving_size_val}")
            run_size_lbl.font.name = 'Arial'
            run_size_lbl.font.size = Pt(8)
            run_size_lbl.font.bold = True
            p_div2 = cell.add_paragraph()
            p_div2.paragraph_format.space_after = Pt(3)
            p_div2_border = parse_xml(r'<w:pBdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:bottom w:val="single" w:sz="18" w:space="1" w:color="000000"/></w:pBdr>')
            p_div2._p.get_or_add_pPr().append(p_div2_border)
            p_head = cell.add_paragraph()
            p_head.paragraph_format.space_after = Pt(2)
            run_amt = p_head.add_run("Amount Per Serving 每份含量：")
            run_amt.font.name = 'Arial'
            run_amt.font.size = Pt(8)
            run_amt.font.bold = True
            p_head.add_run(" " * 15)
            run_dv = p_head.add_run("% Daily Value 在每日营养摄入量中所占百分比")
            run_dv.font.name = 'Arial'
            run_dv.font.size = Pt(8)
            run_dv.font.bold = True
            p_div3 = cell.add_paragraph()
            p_div3.paragraph_format.space_after = Pt(2)
            p_div3_border = parse_xml(r'<w:pBdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:bottom w:val="single" w:sz="24" w:space="1" w:color="000000"/></w:pBdr>')
            p_div3._p.get_or_add_pPr().append(p_div3_border)
            p_prop = cell.add_paragraph()
            p_prop.paragraph_format.space_after = Pt(1)
            run_prop = p_prop.add_run("Proprietary Blend / 专有配方")
            run_prop.font.name = 'Arial'
            run_prop.font.size = Pt(8)
            run_prop.font.bold = True
            p_prop.add_run(" " * 35)
            net_weight_str = parsed.get('net_weight', '0')
            # try to parse net weight if it's full string like 'Net Weight: 150g'
            import re
            nw_val = '0'
            nw_match = re.search(r'(\d+(?:\.\d+)?)\s*g', net_weight_str, re.IGNORECASE)
            if nw_match:
                nw_val = nw_match.group(1)
            servings = parsed.get('servings_per_container', '1')
            s_match = re.search(r'(\d+)', servings)
            try:
                if s_match:
                    nw_val = str(round(float(nw_val) / float(s_match.group(1))))
            except:
                pass
            run_val = p_prop.add_run(f"{nw_val}g   †")
            run_val.font.name = 'Arial'
            run_val.font.size = Pt(8)
            run_val.font.bold = True
            p_ing = cell.add_paragraph()
            p_ing.paragraph_format.space_after = Pt(2)
            p_ing.paragraph_format.left_indent = Pt(10)
            run_ing_en = p_ing.add_run(parsed.get('ingredients', '').replace('Ingredients: ', '') + " / ")
            run_ing_en.font.name = 'Arial'
            run_ing_en.font.size = Pt(7)
            run_ing_zh = p_ing.add_run(parsed.get('ingredients_zh', '').replace('配料: ', ''))
            run_ing_zh.font.name = 'Microsoft YaHei'
            run_ing_zh.font.size = Pt(7)
            run_dagger = p_ing.add_run("  †")
            run_dagger.font.name = 'Arial'
            run_dagger.font.size = Pt(7)
            p_div4 = cell.add_paragraph()
            p_div4.paragraph_format.space_after = Pt(2)
            p_div4_border = parse_xml(r'<w:pBdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:bottom w:val="single" w:sz="18" w:space="1" w:color="000000"/></w:pBdr>')
            p_div4._p.get_or_add_pPr().append(p_div4_border)
            p_foot = cell.add_paragraph()
            p_foot.paragraph_format.space_before = Pt(2)
            p_foot.paragraph_format.space_after = Pt(3)
            run_foot = p_foot.add_run("† Daily Value not established. 每日营养摄入量未确定。")
            run_foot.font.name = 'Arial'
            run_foot.font.size = Pt(7)
            allergens = parsed.get('allergens', '').replace('Allergens: ', '').strip()
            if allergens:
                p_all = cell.add_paragraph()
                p_all.paragraph_format.space_after = Pt(2)
                run_all = p_all.add_run(allergens)
                run_all.font.name = 'Arial'
                run_all.font.size = Pt(7)
                run_all.font.bold = True
            p_div5 = cell.add_paragraph()
            p_div5.paragraph_format.space_after = Pt(3)
            p_div5_border = parse_xml(r'<w:pBdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:bottom w:val="single" w:sz="24" w:space="1" w:color="000000"/></w:pBdr>')
            p_div5._p.get_or_add_pPr().append(p_div5_border)

        else:
                target_container = right_cell if layout_style == 'horizontal' else doc
                table = target_container.add_table(rows=1, cols=1)
                table.alignment = WD_TABLE_ALIGNMENT.CENTER if layout_style != 'horizontal' else WD_TABLE_ALIGNMENT.RIGHT
                table.autofit = False
            
                cell = table.cell(0, 0)
                cell.width = Inches(3.8)
    
                set_cell_border(cell, 
                                top={"sz": 24, "val": "single", "color": "000000"},
                                bottom={"sz": 24, "val": "single", "color": "000000"},
                                left={"sz": 24, "val": "single", "color": "000000"},
                                right={"sz": 24, "val": "single", "color": "000000"})
                set_cell_margins(cell, top=160, bottom=160, left=200, right=200)

                p_nf = cell.paragraphs[0]
                p_nf.alignment = WD_ALIGN_PARAGRAPH.LEFT
                p_nf.paragraph_format.space_after = Pt(2)
                run_nf = p_nf.add_run("Nutrition Facts")
                run_nf.font.name = 'Arial Black'
                run_nf.font.size = Pt(22)
                run_nf.font.bold = True

                servings_per_container = clean_str(parsed.get('servings_per_container', ''), 'Servings Per Container:').strip()
                if servings_per_container:
                    p_serv = cell.add_paragraph()
                    p_serv.paragraph_format.space_after = Pt(1)
                    run_serv_container = p_serv.add_run(f"{servings_per_container} servings per container")
                    run_serv_container.font.name = 'Arial'
                    run_serv_container.font.size = Pt(10)
    
                serving_size_val = clean_str(parsed.get('serving_size', '100g'), 'Serving Size:')
                p_serv_size = cell.add_paragraph()
                p_serv_size.paragraph_format.space_after = Pt(4)
                run_size_lbl = p_serv_size.add_run("Serving size")
                run_size_lbl.font.name = 'Arial Black'
                run_size_lbl.font.size = Pt(10)
                run_size_lbl.font.bold = True
                run_size_space = p_serv_size.add_run(" " * 35)
                run_size_val = p_serv_size.add_run(serving_size_val)
                run_size_val.font.name = 'Arial Black'
                run_size_val.font.size = Pt(10)
                run_size_val.font.bold = True

                p_div2 = cell.add_paragraph()
                p_div2.paragraph_format.space_after = Pt(3)
                p_div2_border = parse_xml(r'<w:pBdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:bottom w:val="single" w:sz="36" w:space="1" w:color="000000"/></w:pBdr>')
                p_div2._p.get_or_add_pPr().append(p_div2_border)

                p_cal = cell.add_paragraph()
                p_cal.paragraph_format.space_after = Pt(2)
                run_cal_amt = p_cal.add_run("Amount per serving\n")
                run_cal_amt.font.name = 'Arial'
                run_cal_amt.font.size = Pt(8)
                run_cal_amt.font.bold = True
    
                run_cal_lbl = p_cal.add_run("Calories")
                run_cal_lbl.font.name = 'Arial Black'
                run_cal_lbl.font.size = Pt(16)
                run_cal_lbl.font.bold = True
    
                cal_val = parsed.get("energy", "0")
                run_cal_space = p_cal.add_run(" " * 28)
                run_cal_val = p_cal.add_run(str(cal_val))
                run_cal_val.font.name = 'Arial Black'
                run_cal_val.font.size = Pt(24)
                run_cal_val.font.bold = True

                p_div3 = cell.add_paragraph()
                p_div3.paragraph_format.space_after = Pt(2)
                p_div3_border = parse_xml(r'<w:pBdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:bottom w:val="single" w:sz="18" w:space="1" w:color="000000"/></w:pBdr>')
                p_div3._p.get_or_add_pPr().append(p_div3_border)

                p_dv = cell.add_paragraph()
                p_dv.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                p_dv.paragraph_format.space_after = Pt(2)
                run_dv = p_dv.add_run("% Daily Value*")
                run_dv.font.name = 'Arial'
                run_dv.font.size = Pt(8)
                run_dv.font.bold = True

                p_div4 = cell.add_paragraph()
                p_div4.paragraph_format.space_after = Pt(1)
                p_div4_border = parse_xml(r'<w:pBdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:bottom w:val="single" w:sz="12" w:space="1" w:color="000000"/></w:pBdr>')
                p_div4._p.get_or_add_pPr().append(p_div4_border)

                dv_standards = {
                    "fat": 78, "satfat": 20, "cholesterol": 300, "sodium": 2300, "carbs": 275, "fiber": 28
                }

                def get_dv_pct(val, key):
                    if not key or key not in dv_standards or val is None:
                        return ""
                    return f"{round((float(val) / dv_standards[key]) * 100)}%"

                fat_str = clean_str(parsed.get('fat', '0g'), 'Fat ')
                protein_str = clean_str(parsed.get('protein', '0g'), 'Protein ')
    
                nutrients = [
                    ("Total Fat", f"{extract_g_value(fat_str)}g", get_dv_pct(extract_g_value(fat_str), 'fat')),
                    ("  Saturated Fat", "0g", ""), # Default mock as we don't have deep parsed data
                    ("  Trans Fat", "0g", ""),
                    ("Cholesterol", "0mg", ""),
                    ("Sodium", "0mg", ""),
                    ("Total Carbohydrate", "0g", ""),
                    ("  Dietary Fiber", "0g", ""),
                    ("  Total Sugars", "0g", ""),
                    ("Protein", f"{extract_g_value(protein_str)}g", "")
                ]

                for name, value, dv in nutrients:
                    p_nut = cell.add_paragraph()
                    p_nut.paragraph_format.space_after = Pt(2)
                    p_nut_border = parse_xml(r'<w:pBdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:bottom w:val="single" w:sz="4" w:space="1" w:color="E0E0E0"/></w:pBdr>')
                    p_nut._p.get_or_add_pPr().append(p_nut_border)

                    is_bold_name = name.strip() in ["Total Fat", "Cholesterol", "Sodium", "Total Carbohydrate", "Protein"]
        
                    run_n = p_nut.add_run(name + " ")
                    run_n.font.name = 'Arial'
                    run_n.font.size = Pt(9)
                    run_n.font.bold = is_bold_name
        
                    run_v = p_nut.add_run(value)
                    run_v.font.name = 'Arial'
                    run_v.font.size = Pt(9)
        
                    if dv:
                        run_space = p_nut.add_run(" " * (30 - len(name) - len(value)))
                        run_dv_val = p_nut.add_run(dv)
                        run_dv_val.font.name = 'Arial Black'
                        run_dv_val.font.size = Pt(9)
                        run_dv_val.font.bold = True

                p_div_before_foot = cell.add_paragraph()
                p_div_before_foot.paragraph_format.space_after = Pt(2)
                p_div_before_foot_border = parse_xml(r'<w:pBdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:bottom w:val="single" w:sz="24" w:space="1" w:color="000000"/></w:pBdr>')
                p_div_before_foot._p.get_or_add_pPr().append(p_div_before_foot_border)

                p_foot = cell.add_paragraph()
                p_foot.paragraph_format.space_before = Pt(2)
                p_foot.paragraph_format.space_after = Pt(3)
                run_foot = p_foot.add_run(
                    "* The % Daily Value (DV) tells you how much a nutrient in a serving of food contributes to a daily diet. "
                    "2,000 calories a day is used for general nutrition advice."
                )
                run_foot.font.name = 'Arial'
                run_foot.font.size = Pt(6)
                run_foot.font.color.rgb = RGBColor(80, 80, 80)

        elif block == 'ingredients':
            target_container = left_cell if layout_style == 'horizontal' else doc
            target_container.add_paragraph() # Spacing
            p_ing = target_container.add_paragraph()
            p_ing.paragraph_format.space_after = Pt(2)
            run_ing_title = p_ing.add_run("INGREDIENTS: ")
            run_ing_title.font.name = 'Arial Black'
            run_ing_title.font.size = Pt(9)
            run_ing_title.font.bold = True
    
            run_ing_text = p_ing.add_run(clean_str(parsed.get('ingredients', ''), 'Ingredients: '))
            run_ing_text.font.name = 'Arial'
            run_ing_text.font.size = Pt(9)
    
            allergens = clean_str(parsed.get('allergens', ''), 'Allergens: ')
            if allergens:
                p_all = target_container.add_paragraph()
                p_all.paragraph_format.space_after = Pt(6)
                run_all_title = p_all.add_run("CONTAINS: ")
                run_all_title.font.name = 'Arial Black'
                run_all_title.font.size = Pt(9)
                run_all_title.font.bold = True
                
                run_all = p_all.add_run(allergens.replace("Contains", "").strip())
                run_all.font.name = 'Arial'
                run_all.font.size = Pt(9)

        elif block == 'meta':
            target_container = left_cell if layout_style == 'horizontal' else doc
            dist_by = clean_str(parsed.get("distributed_by", "TEE SENG TRADING INC, 3400 Cottage Way, Sacramento, CA 95825"), 'Distributed By: ')
            meta_lines = [
                ("SHELF LIFE:", clean_str(parsed.get("shelf_life", ""), 'Shelf Life: ')),
                ("DISTRIBUTED BY:", ""),
                (dist_by, "")
            ]
            for key, val in meta_lines:
                p_meta = target_container.add_paragraph()
                p_meta.paragraph_format.space_after = Pt(0.5)
                run_k = p_meta.add_run(key + (" " if val else ""))
                if key in ["SHELF LIFE:", "DISTRIBUTED BY:"]:
                    run_k.font.name = 'Arial Black'
                    run_k.font.bold = True
                else:
                    run_k.font.name = 'Arial'
                run_k.font.size = Pt(8)
                
                if val:
                    run_v = p_meta.add_run(val)
                    run_v.font.name = 'Arial'
                    run_v.font.size = Pt(8)

        elif block == 'custom':
            target_container = left_cell if layout_style == 'horizontal' else doc
            custom_lines = []
            custom_fields = parsed.get("custom", [])
            for c in custom_fields:
                zh = c.get('zh', '')
                if zh and zh != 'Original text (optional)':
                    custom_lines.append((zh + ":", c.get('en', '')))
                else:
                    custom_lines.append((c.get('en', ''), ""))

            for key, val in custom_lines:
                p_c = target_container.add_paragraph()
                p_c.paragraph_format.space_after = Pt(0.5)
                run_k = p_c.add_run(key + (" " if val else ""))
                run_k.font.name = 'Arial'
                run_k.font.size = Pt(8)
                
                if val:
                    run_v = p_c.add_run(val)
                    run_v.font.name = 'Arial'
                    run_v.font.size = Pt(8)

            target_container.add_paragraph().paragraph_format.space_after = Pt(10)
            net_wt = clean_str(parsed.get('net_weight', ''), 'Net Weight: ')
            if net_wt:
                p_nw = target_container.add_paragraph()
                p_nw.paragraph_format.space_after = Pt(0.5)
                r_nw = p_nw.add_run(f"NET WT: {net_wt}")
                r_nw.font.name = 'Arial Black'
                r_nw.font.size = Pt(8)
                r_nw.font.bold = True

            p_poc = target_container.add_paragraph()
            p_poc.paragraph_format.space_after = Pt(0.5)
            r_poc = p_poc.add_run("PRODUCT OF CHINA")
            r_poc.font.name = 'Arial Black'
            r_poc.font.size = Pt(8)
            r_poc.font.bold = True

        elif block == 'warning':
            target_container = right_cell if layout_style == 'horizontal' else doc
            p_space = target_container.add_paragraph()
            p_space.paragraph_format.space_after = Pt(6)
    
            prop_table = target_container.add_table(rows=1, cols=1)
            p_cell = prop_table.cell(0, 0)
            set_cell_border(p_cell, top={"sz": 12, "val": "single", "color": "000000"},
                                    bottom={"sz": 12, "val": "single", "color": "000000"},
                                    left={"sz": 12, "val": "single", "color": "000000"},
                                    right={"sz": 12, "val": "single", "color": "000000"})
    
            p_prop_title = p_cell.paragraphs[0]
            p_prop_title.paragraph_format.space_after = Pt(2)
            r_prop_title = p_prop_title.add_run("⚠ California Proposition 65 Warning")
            r_prop_title.font.name = 'Arial Black'
            r_prop_title.font.size = Pt(8)
            r_prop_title.font.bold = True
    
            p_prop_body = p_cell.add_paragraph()
            p_prop_body.paragraph_format.space_after = Pt(0)
            r_prop_body = p_prop_body.add_run(
                "This product can expose you to chemicals including lead and cadmium, "
                "which are known to the State of California to cause cancer and birth "
                "defects or other reproductive harm. For more information, go to www.P65Warnings.ca.gov."
            )
            r_prop_body.font.name = 'Arial'
            r_prop_body.font.size = Pt(8)

    f = BytesIO()
    doc.save(f)
    f.seek(0)
    return f
