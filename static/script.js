const uploadArea = document.getElementById('uploadArea');
const fileInput = document.getElementById('fileInput');
const processBtn = document.getElementById('processBtn');
const imagePreview = document.getElementById('imagePreview');
const noImageMsg = document.getElementById('noImageMsg');
const statusMsg = document.getElementById('statusMsg');
const editorContainer = document.getElementById('editorContainer');
const exportBtn = document.getElementById('exportBtn');
const exportWordBtn = document.getElementById('exportWordBtn');
const addBtn = document.getElementById('addBtn');

let selectedFile = null;
let currentIsSupplement = false;

// Drag and Drop Handlers
uploadArea.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadArea.classList.add('dragover');
});

uploadArea.addEventListener('dragleave', () => {
    uploadArea.classList.remove('dragover');
});

uploadArea.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadArea.classList.remove('dragover');
    if (e.dataTransfer.files.length) {
        handleFileSelect(e.dataTransfer.files[0]);
    }
});

uploadArea.addEventListener('click', () => {
    fileInput.click();
});

fileInput.addEventListener('change', (e) => {
    if (e.target.files.length) {
        handleFileSelect(e.target.files[0]);
    }
});

function handleFileSelect(file) {
    selectedFile = file;
    processBtn.disabled = false;
    
    // Preview Image
    if (file.type.startsWith('image/')) {
        const reader = new FileReader();
        reader.onload = (e) => {
            imagePreview.src = e.target.result;
            imagePreview.style.display = 'block';
            noImageMsg.style.display = 'none';
        };
        reader.readAsDataURL(file);
    } else if (file.type === 'application/pdf') {
        noImageMsg.textContent = "PDF Uploaded (Preview available after processing)";
        imagePreview.style.display = 'none';
        noImageMsg.style.display = 'block';
    }
    
    statusMsg.textContent = `File loaded: ${file.name}`;
}

// Process Button
processBtn.addEventListener('click', async () => {
    if (!selectedFile) return;

    const apiKey = document.getElementById('apiKey').value.trim();
    if (!apiKey) {
        alert("Please enter your Google Gemini API Key. Since you are a Plus user, you can generate a free developer key at aistudio.google.com!");
        // We allow continuing for the sake of the mock demo if they really want,
        // but let's encourage them to use it if they have it.
        // Actually, we'll proceed to hit the backend anyway, the backend will use mock if no real key is sent.
    }

    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('api_key', apiKey); // Send API key to backend

    processBtn.disabled = true;
    processBtn.textContent = 'Processing...';
    statusMsg.textContent = 'Extracting and translating text...';
    editorContainer.innerHTML = '<div class="placeholder-msg">Loading AI translation...</div>';

    try {
        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });

        const result = await response.json();
        
        if (response.ok) {
            statusMsg.textContent = 'Processing complete!';
            currentIsSupplement = result.is_supplement || false;
            renderEditor(result.data);
            exportBtn.style.display = 'block';
            exportWordBtn.style.display = 'block';
            document.getElementById('layoutStyleSelector').style.display = 'block';
        } else {
            throw new Error(result.error || 'Upload failed');
        }
    } catch (err) {
        statusMsg.textContent = `Error: ${err.message}`;
        editorContainer.innerHTML = `<div class="placeholder-msg" style="color:red;">Error processing file.</div>`;
    } finally {
        processBtn.disabled = false;
        processBtn.textContent = 'Extract & Translate';
    }
});

function renderEditor(data) {
    editorContainer.innerHTML = '';
    
    data.forEach(item => {
        const row = document.createElement('div');
        row.className = `editor-row ${item.defaultAction === 'delete' ? 'deleted' : ''}`;
        row.id = `row-${item.id}`;
        
        // Content
        const contentDiv = document.createElement('div');
        contentDiv.className = 'row-content';
        
        const dragHandle = document.createElement('span');
        dragHandle.className = 'drag-handle';
        dragHandle.innerHTML = '≡';
        dragHandle.title = 'Drag to reorder';
        
        const badge = document.createElement('span');
        badge.className = 'row-badge';
        badge.textContent = item.type;
        
        const zhText = document.createElement('div');
        zhText.className = 'row-zh';
        zhText.textContent = item.zh;
        
        const enInput = document.createElement('textarea');
        enInput.className = 'row-en-input';
        enInput.value = item.en;
        enInput.disabled = item.defaultAction === 'delete';
        
        contentDiv.appendChild(badge);
        contentDiv.appendChild(zhText);
        contentDiv.appendChild(enInput);
        
        // Action Button
        const actionBtn = document.createElement('button');
        actionBtn.className = 'danger-icon-btn';
        actionBtn.innerHTML = item.defaultAction === 'delete' ? '➕' : '🗑️';
        actionBtn.title = item.defaultAction === 'delete' ? 'Restore' : 'Delete';
        
        actionBtn.onclick = () => {
            if (row.classList.contains('deleted')) {
                row.classList.remove('deleted');
                enInput.disabled = false;
                actionBtn.innerHTML = '🗑️';
                actionBtn.title = 'Delete';
            } else {
                row.classList.add('deleted');
                enInput.disabled = true;
                actionBtn.innerHTML = '➕';
                actionBtn.title = 'Restore';
            }
        };
        
        row.appendChild(dragHandle);
        row.appendChild(contentDiv);
        row.appendChild(actionBtn);
        
        editorContainer.appendChild(row);
    });
    
    // Initialize Sortable for rows
    new Sortable(editorContainer, {
        animation: 150,
        handle: '.drag-handle',
        ghostClass: 'sortable-ghost'
    });
    
    // Show and initialize Layout Designer
    const layoutPanel = document.getElementById('layoutPanel');
    const layoutContainer = document.getElementById('layoutContainer');
    layoutPanel.style.display = 'block';
    new Sortable(layoutContainer, {
        animation: 150,
        handle: '.drag-handle',
        ghostClass: 'sortable-ghost'
    });
}

// Add New Row
addBtn.addEventListener('click', () => {
    if (editorContainer.querySelector('.placeholder-msg')) {
        editorContainer.innerHTML = ''; // clear placeholder
        exportBtn.style.display = 'block';
        exportWordBtn.style.display = 'block';
        document.getElementById('layoutStyleSelector').style.display = 'block';
    }
    
    const rowId = Date.now();
    const row = document.createElement('div');
    row.className = `editor-row`;
    row.id = `row-${rowId}`;
    
    const contentDiv = document.createElement('div');
    contentDiv.className = 'row-content';
    
    const dragHandle = document.createElement('span');
    dragHandle.className = 'drag-handle';
    dragHandle.innerHTML = '≡';
    dragHandle.title = 'Drag to reorder';
    
    const badge = document.createElement('span');
    badge.className = 'row-badge';
    badge.textContent = 'Custom';
    
    const zhInput = document.createElement('input');
    zhInput.className = 'row-en-input';
    zhInput.placeholder = 'Original text (optional)';
    zhInput.style.minHeight = '30px';
    zhInput.style.marginBottom = '4px';
    
    const enInput = document.createElement('textarea');
    enInput.className = 'row-en-input';
    enInput.placeholder = 'Translated text';
    
    contentDiv.appendChild(badge);
    contentDiv.appendChild(zhInput);
    contentDiv.appendChild(enInput);
    
    const actionBtn = document.createElement('button');
    actionBtn.className = 'danger-icon-btn';
    actionBtn.innerHTML = '🗑️';
    actionBtn.onclick = () => row.remove();
    
    row.appendChild(dragHandle);
    row.appendChild(contentDiv);
    row.appendChild(actionBtn);
    
    editorContainer.appendChild(row);
});

// Export Final Result
exportBtn.addEventListener('click', async () => {
    exportBtn.disabled = true;
    exportBtn.textContent = 'Generating PDF...';
    
    const activeRows = editorContainer.querySelectorAll('.editor-row:not(.deleted)');
    let finalData = [];
    
    activeRows.forEach(row => {
        const typeBadge = row.querySelector('.row-badge');
        const type = typeBadge ? typeBadge.textContent.toLowerCase() : 'custom';
        const inputs = row.querySelectorAll('.row-en-input');
        // Custom rows have two inputs (zh, en), standard have one textarea (en)
        if(inputs.length === 2) {
            finalData.push({ type, zh: inputs[0].value, en: inputs[1].value });
        } else {
            const zh = row.querySelector('.row-zh').textContent;
            const en = inputs[0].value;
            finalData.push({ type, zh, en });
        }
    });
    
    // Get layout order
    const layoutBlocks = document.querySelectorAll('#layoutContainer .layout-block');
    const layoutOrder = Array.from(layoutBlocks).map(b => b.getAttribute('data-id'));
    const layoutStyle = document.querySelector('input[name="layoutStyle"]:checked').value;
    
    console.log("Final Extracted Label Data:", finalData);
    console.log("Layout Order:", layoutOrder);
    
    try {
        const response = await fetch('/export', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ data: finalData, layout_order: layoutOrder, layout_style: layoutStyle, is_supplement: currentIsSupplement })
        });
        
        if (response.ok) {
            const htmlContent = await response.text();
            // Open in new window for printing
            const printWindow = window.open('', '_blank');
            printWindow.document.write(htmlContent);
            printWindow.document.close();
            
            // Give it a moment to load styles before opening print dialog
            setTimeout(() => {
                printWindow.print();
            }, 500);
        } else {
            alert('Failed to generate label.');
        }
    } catch (err) {
        console.error(err);
        alert('Error communicating with server.');
    } finally {
        exportBtn.disabled = false;
        exportBtn.textContent = 'Export Final Label';
    }
});

// Export to Word
exportWordBtn.addEventListener('click', async () => {
    exportWordBtn.disabled = true;
    exportWordBtn.textContent = 'Generating Word Doc...';
    
    const activeRows = editorContainer.querySelectorAll('.editor-row:not(.deleted)');
    let finalData = [];
    
    activeRows.forEach(row => {
        const typeBadge = row.querySelector('.row-badge');
        const type = typeBadge ? typeBadge.textContent.toLowerCase() : 'custom';
        const inputs = row.querySelectorAll('.row-en-input');
        if(inputs.length === 2) {
            finalData.push({ type, zh: inputs[0].value, en: inputs[1].value });
        } else {
            const zh = row.querySelector('.row-zh').textContent;
            const en = inputs[0].value;
            finalData.push({ type, zh, en });
        }
    });
    
    // Get layout order
    const layoutBlocks = document.querySelectorAll('#layoutContainer .layout-block');
    const layoutOrder = Array.from(layoutBlocks).map(b => b.getAttribute('data-id'));
    const layoutStyle = document.querySelector('input[name="layoutStyle"]:checked').value;
    
    try {
        const response = await fetch('/export_word', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ data: finalData, layout_order: layoutOrder, layout_style: layoutStyle, is_supplement: currentIsSupplement })
        });
        
        if (response.ok) {
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.style.display = 'none';
            a.href = url;
            a.download = 'FDA_Label.docx';
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
        } else {
            alert('Failed to generate Word document.');
        }
    } catch (err) {
        console.error(err);
        alert('Error communicating with server.');
    } finally {
        exportWordBtn.disabled = false;
        exportWordBtn.textContent = 'Export to Word';
    }
});
