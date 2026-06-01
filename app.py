from flask import Flask, request, jsonify, send_from_directory, render_template
import os
import time
import json
import fitz  # PyMuPDF

app = Flask(__name__, static_folder='static')

# Ensure uploads directory exists
UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
        
    if file:
        filepath = os.path.join(UPLOAD_FOLDER, file.filename)
        file.save(filepath)
        
        api_key = request.form.get('api_key', '')
        
        # 1. Try to extract text if it's a PDF
        extracted_text = file.filename
        if filepath.lower().endswith('.pdf'):
            try:
                doc = fitz.open(filepath)
                text = ""
                for page in doc:
                    text += page.get_text()
                extracted_text = text + " " + file.filename
            except Exception as e:
                print(f"Error reading PDF: {e}")
        elif filepath.lower().endswith(('.png', '.jpg', '.jpeg')) and api_key:
            import urllib.request
            import base64
            try:
                with open(filepath, "rb") as image_file:
                    encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
                mime_type = 'image/jpeg' if filepath.lower().endswith(('.jpg', '.jpeg')) else 'image/png'
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
                headers = {'Content-Type': 'application/json'}
                data = {
                    "contents": [{
                        "parts": [
                            {"text": "Extract all the text in this image accurately, including the product name, ingredients, and nutrition info. Just output the text."},
                            {
                                "inline_data": {
                                    "mime_type": mime_type,
                                    "data": encoded_string
                                }
                            }
                        ]
                    }]
                }
                req = urllib.request.Request(url, data=json.dumps(data).encode('utf-8'), headers=headers, method='POST')
                with urllib.request.urlopen(req) as response:
                    result = json.loads(response.read().decode())
                    ocr_text = result.get('candidates', [{}])[0].get('content', {}).get('parts', [{}])[0].get('text', '')
                    if ocr_text:
                        extracted_text = ocr_text + " " + file.filename
                        print(f"Gemini OCR success! Extracted {len(ocr_text)} chars.")
            except Exception as e:
                print(f"Error calling Gemini API: {e}")
                
        # 2. Search database for a matching product
        json_path = os.path.join(app.root_path, "translated_labels.json")
        matched_item = None
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                db = json.load(f)
                # First try exact match: Does the extracted text contain the full product name?
                for item in db:
                    if item.get("prodNameZh", "") and item["prodNameZh"] in extracted_text:
                        matched_item = item
                        break
                # Fallback to fuzzy match: Does the filename or text contain key parts of the product name?
                if not matched_item:
                    for item in db:
                        name = item.get("prodNameZh", "")
                        # E.g. If name is "头水绿紫菜" and user uploaded "紫菜.pdf"
                        if name:
                            # Use common keywords to match
                            keywords = ["凤梨酥", "四宝糖", "紫菜", "芒果酥", "沙茶酱", "荔枝酥", "鳕鱼", "凉果", "茶", "tea"]
                            for kw in keywords:
                                if kw in extracted_text and kw in name:
                                    matched_item = item
                                    break
                        if matched_item:
                            break
        except Exception as e:
            print(f"Error reading db: {e}")

        if matched_item:
            # Try to extract Net Weight directly from the PDF text
            import re
            net_weight_g = ""
            nw_match = re.search(r'净含量\s*[:：]?\s*(\d+(?:\.\d+)?)\s*(克|g|kg)', extracted_text, re.IGNORECASE)
            if nw_match:
                net_weight_g = nw_match.group(1)
                if nw_match.group(2).lower() == 'kg':
                    net_weight_g = str(float(net_weight_g) * 1000)
            else:
                # Fallback to calculating it if the PDF is an image without extractable text
                serve_size = matched_item.get('serveSizeG', 0)
                serve_per = matched_item.get('servePerContainer', 0)
                net_weight_g = str(int(serve_size * serve_per)) if serve_size and serve_per else ""
                
            serve_size = matched_item.get('serveSizeG', 0)
            serve_size_desc = matched_item.get('serveSizeDesc', str(serve_size) + 'g')
            
            servings_per_container = "1"
            if net_weight_g and serve_size:
                try:
                    servings_per_container = str(round(float(net_weight_g) / float(serve_size)))
                except:
                    pass

            # Strip weight prefixes from titles (e.g. "300g Mango Soft Cake" -> "Mango Soft Cake")
            title_zh = matched_item.get("prodNameZh", "")
            title_en = matched_item.get("prodNameEn", "")
            title_zh = re.sub(r'^\d+(?:\.\d+)?\s*(克|g|kg)\s*', '', title_zh, flags=re.IGNORECASE)
            title_en = re.sub(r'^\d+(?:\.\d+)?\s*(克|g|kg)\s*', '', title_en, flags=re.IGNORECASE)

            # Build results dynamically
            mock_results = [
                {"id": 1, "type": "barcode", "zh": "条码", "en": "Barcode", "defaultAction": "delete"},
                {"id": 2, "type": "title", "zh": title_zh, "en": title_en, "defaultAction": "keep"},
                {"id": 3, "type": "meta", "zh": f"净含量: {net_weight_g}克", "en": f"Net Weight: {net_weight_g}g", "defaultAction": "keep"},
                {"id": 4, "type": "meta", "zh": f"加工方式: {matched_item.get('methodZh', '')}", "en": f"Processing Method: {matched_item.get('methodEn', '')}", "defaultAction": "keep"},
                {"id": 5, "type": "meta", "zh": f"产品类型: {matched_item.get('typeZh', '')}", "en": f"Product Category: {matched_item.get('typeEn', '')}", "defaultAction": "keep"},
                {"id": 6, "type": "ingredient", "zh": f"配料: {matched_item.get('ingZh', '')}", "en": f"Ingredients: {matched_item.get('ingEn', '')}", "defaultAction": "keep"},
                {"id": 7, "type": "meta", "zh": f"产品标准号: {matched_item.get('standardZh', '')}", "en": f"Product Standard No.: {matched_item.get('standardEn', '')}", "defaultAction": "keep"},
                {"id": 8, "type": "allergen", "zh": f"致敏物质: {matched_item.get('allergenZh', '')}", "en": f"Allergens: {matched_item.get('allergenEn', '')}", "defaultAction": "keep"},
                {"id": 9, "type": "meta", "zh": f"保质期: {matched_item.get('shelfLifeZh', '')}", "en": f"Shelf Life: {matched_item.get('shelfLifeEn', '')}", "defaultAction": "keep"},
                {"id": 10, "type": "meta", "zh": f"生产日期: {matched_item.get('prodDateZh', '')}", "en": f"Production Date: See on package", "defaultAction": "keep"},
                {"id": 11, "type": "meta", "zh": f"贮存条件: {matched_item.get('storageZh', '')}", "en": f"Storage: {matched_item.get('storageEn', '')}", "defaultAction": "keep"},
                {"id": 12, "type": "meta", "zh": "经销商: TEE SENG TRADING INC", "en": "Distributed By: TEE SENG TRADING INC, 3400 Cottage Way, Sacramento, CA 95825", "defaultAction": "keep"},
                {"id": 13, "type": "meta", "zh": f"单次食用量: {serve_size_desc}", "en": f"Serving Size: {serve_size_desc}", "defaultAction": "keep"},
                {"id": 14, "type": "meta", "zh": f"每包装份数: {servings_per_container}", "en": f"Servings Per Container: {servings_per_container}", "defaultAction": "keep"},
                {"id": 16, "type": "nutrition", "zh": f"能量 {matched_item.get('nutEnergyZh', '')} {matched_item.get('nutEnergyUnit', '')}", "en": f"Energy {matched_item.get('nutEnergyZh', '')} {matched_item.get('nutEnergyUnit', '')}", "defaultAction": "keep"},
                {"id": 17, "type": "nutrition", "zh": f"蛋白质 {matched_item.get('nutProteinZh', '')} g", "en": f"Protein {matched_item.get('nutProteinZh', '')} g", "defaultAction": "keep"},
                {"id": 18, "type": "nutrition", "zh": f"脂肪 {matched_item.get('nutFatZh', '')} g", "en": f"Fat {matched_item.get('nutFatZh', '')} g", "defaultAction": "keep"}
            ]
        else:
            # Fallback mock data
            mock_results = [
                {"id": 2, "type": "title", "zh": "鸭屎香凤梨酥", "en": "Ya Shi Xiang Pineapple Cake", "defaultAction": "keep"},
                {"id": 5, "type": "ingredient", "zh": "配料: 馅料>=50%(冬瓜, 白砂糖...)", "en": "Ingredients: Filling >= 50% (Winter Melon, Sugar...)", "defaultAction": "keep"},
                {"id": 16, "type": "nutrition", "zh": "能量 1722 kJ 21%", "en": "Energy 1722 kJ 21%", "defaultAction": "keep"},
            ]
            
        time.sleep(1)
        
        return jsonify({
            "message": "File processed successfully",
            "filename": file.filename,
            "data": mock_results,
            "is_supplement": matched_item.get("isSupplement", False) if matched_item else False
        })

@app.route('/export', methods=['POST'])
def export_label():
    import re
    req_data = request.json
    data = req_data.get('data', [])
    layout_order = req_data.get('layout_order', ['title', 'nutrition', 'ingredients', 'meta', 'custom', 'warning'])
    layout_style = req_data.get('layout_style', 'vertical')
    is_supplement = req_data.get('is_supplement', False)
    
    parsed_data = {'custom': []}
    for item in data:
        t = item.get('type', '').lower()
        val = item.get('en', '')
        zh_val = item.get('zh', '')
        
        if t == 'title':
            parsed_data['title_en'] = val
            parsed_data['title_zh'] = zh_val
        elif t == 'ingredient':
            parsed_data['ingredients'] = val
            parsed_data['ingredients_zh'] = zh_val
        elif t == 'allergen':
            parsed_data['allergens'] = val
        elif t == 'meta':
            if 'Net Weight' in val or '净含量' in zh_val:
                parsed_data['net_weight'] = val
            elif 'Shelf Life' in val or '保质期' in zh_val:
                parsed_data['shelf_life'] = val
            elif 'Production Date' in val or '生产日期' in zh_val:
                parsed_data['production_date'] = val
            elif 'Storage' in val or '贮存' in zh_val:
                parsed_data['storage'] = val
            elif 'Distributed By' in val or '经销商' in zh_val:
                parsed_data['distributed_by'] = val
            elif 'Serving Size' in val or '单次食用量' in zh_val:
                parsed_data['serving_size'] = val
            elif 'Servings Per Container' in val or '每包装份数' in zh_val:
                parsed_data['servings_per_container'] = val
        elif t == 'nutrition':
            if 'Energy' in val or '能量' in zh_val:
                # Extract kJ using regex
                match = re.search(r'(\d+)\s*kJ', val, re.IGNORECASE)
                if match:
                    kj = int(match.group(1))
                    parsed_data['energy'] = str(round(kj / 4.184))
                else:
                    parsed_data['energy'] = val
            elif 'Protein' in val or '蛋白质' in zh_val:
                parsed_data['protein'] = val
            elif 'Fat' in val or '脂肪' in zh_val:
                parsed_data['fat'] = val
        elif t == 'custom':
            parsed_data['custom'].append({'zh': zh_val, 'en': val})
                
    return render_template('print_label.html', raw_data=data, parsed=parsed_data, layout_order=layout_order, layout_style=layout_style, is_supplement=is_supplement)

@app.route('/export_word', methods=['POST'])
def export_word():
    import re
    from docx_exporter import generate_word_document
    from flask import send_file
    
    req_data = request.json
    data = req_data.get('data', [])
    layout_order = req_data.get('layout_order', ['title', 'nutrition', 'ingredients', 'meta', 'custom', 'warning'])
    layout_style = req_data.get('layout_style', 'vertical')
    is_supplement = req_data.get('is_supplement', False)
    
    parsed_data = {'custom': []}
    for item in data:
        t = item.get('type', '').lower()
        val = item.get('en', '')
        zh_val = item.get('zh', '')
        
        if t == 'title':
            parsed_data['title_en'] = val
            parsed_data['title_zh'] = zh_val
        elif t == 'ingredient':
            parsed_data['ingredients'] = val
            parsed_data['ingredients_zh'] = zh_val
        elif t == 'allergen':
            parsed_data['allergens'] = val
        elif t == 'meta':
            if 'Net Weight' in val or '净含量' in zh_val:
                parsed_data['net_weight'] = val
            elif 'Shelf Life' in val or '保质期' in zh_val:
                parsed_data['shelf_life'] = val
            elif 'Production Date' in val or '生产日期' in zh_val:
                parsed_data['production_date'] = val
            elif 'Storage' in val or '贮存' in zh_val:
                parsed_data['storage'] = val
            elif 'Distributed By' in val or '经销商' in zh_val:
                parsed_data['distributed_by'] = val
            elif 'Serving Size' in val or '单次食用量' in zh_val:
                parsed_data['serving_size'] = val
            elif 'Servings Per Container' in val or '每包装份数' in zh_val:
                parsed_data['servings_per_container'] = val
        elif t == 'nutrition':
            if 'Energy' in val or '能量' in zh_val:
                match = re.search(r'(\d+)\s*kJ', val, re.IGNORECASE)
                if match:
                    kj = int(match.group(1))
                    parsed_data['energy'] = str(round(kj / 4.184))
                else:
                    parsed_data['energy'] = val
            elif 'Protein' in val or '蛋白质' in zh_val:
                parsed_data['protein'] = val
            elif 'Fat' in val or '脂肪' in zh_val:
                parsed_data['fat'] = val
        elif t == 'custom':
            parsed_data['custom'].append({'zh': zh_val, 'en': val})
                
    parsed_data['is_supplement'] = is_supplement            
    f = generate_word_document(parsed_data, layout_order, layout_style)
    return send_file(
        f,
        as_attachment=True,
        download_name='FDA_Label.docx',
        mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    )

if __name__ == '__main__':
    app.run(debug=True, port=5000)
