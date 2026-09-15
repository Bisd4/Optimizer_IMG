/**
 * app.js – Frontend Logic for Optimizer IMG Web App (v2.1 Resaltado de Ahorro).
 * Implements 3-step UX flow:
 *   Step 1: Upload Files/Folders -> Stage in Queue
 *   Step 2: Config Quality Slider (Traffic Light Semáforo) & Size Preset
 *   Step 3: Click "Procesar Imágenes" -> Convert -> Download Individual or ZIP
 */

document.addEventListener('DOMContentLoaded', () => {
    // UI Elements
    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');
    const folderInput = document.getElementById('folder-input');
    const btnSelectFiles = document.getElementById('btn-select-files');
    const btnSelectFolder = document.getElementById('btn-select-folder');

    const stagedSection = document.getElementById('staged-section');
    const stagedCount = document.getElementById('staged-count');
    const stagedPreviewGrid = document.getElementById('staged-preview-grid');
    const btnClearStaged = document.getElementById('btn-clear-staged');

    const qualityRange = document.getElementById('quality-range');
    const qualityVal = document.getElementById('quality-val');
    const qualityHint = document.getElementById('quality-hint');
    const trafficDot = document.getElementById('traffic-dot');
    const trafficBox = document.getElementById('traffic-box');
    const trafficTitle = document.getElementById('traffic-title');
    const sizePreset = document.getElementById('size-preset');
    const btnProcessAll = document.getElementById('btn-process-all');

    const progressCard = document.getElementById('progress-card');
    const progressStatus = document.getElementById('progress-status');
    const progressPercent = document.getElementById('progress-percent');
    const progressFill = document.getElementById('progress-fill');

    const resultsSection = document.getElementById('results-section');
    const statTotal = document.getElementById('stat-total');
    const statOrig = document.getElementById('stat-orig');
    const statConv = document.getElementById('stat-conv');
    const statSavings = document.getElementById('stat-savings');

    const cardsGrid = document.getElementById('cards-grid');
    const btnDownloadZip = document.getElementById('btn-download-zip');

    // Staged files queue
    let stagedFiles = [];

    // Helper: format bytes
    function formatBytes(bytes) {
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
    }

    // ── Traffic Light Semáforo Logic ─────────────────────────────────────────
    function updateTrafficLight(val) {
        let color, title, hint;

        if (val <= 30) {
            color = 'var(--traffic-red)';
            title = '🔴 Alta Compresión (Pérdida de Nitidez Visible)';
            hint = 'Archivos extremadamente ligeros (miniaturas/íconos). Se notarán artefactos de compresión.';
        } else if (val <= 55) {
            color = 'var(--traffic-orange)';
            title = '🟠 Compresión Media (Web & E-Commerce)';
            hint = 'Buen equilibrio para blogs y tiendas. Ligera reducción de textura en zoom alto.';
        } else if (val <= 75) {
            color = 'var(--traffic-green)';
            title = '🟢 Balance Óptimo (Recomendado)';
            hint = 'Excelente relación peso/calidad para la mayoría de sitios web, sin degradación perceptible.';
        } else if (val <= 90) {
            color = 'var(--traffic-blue)';
            title = '🔵 Alta Fidelidad (Fotografías HD)';
            hint = 'Preserva detalles profesionales. Recomendado para portafolios y fotografía.';
        } else {
            color = 'var(--traffic-purple)';
            title = '🟣 Máxima Calidad (Sin Pérdida Visually Lossless)';
            hint = 'Calidad idéntica al original. Reducción de peso conservadora.';
        }

        qualityVal.textContent = `${val}%`;
        qualityVal.style.backgroundColor = color;
        trafficDot.style.backgroundColor = color;
        trafficDot.style.boxShadow = `0 0 10px ${color}`;
        trafficBox.style.borderLeftColor = color;
        trafficTitle.textContent = title;
        trafficTitle.style.color = color;
        qualityHint.textContent = hint;
    }

    qualityRange.addEventListener('input', (e) => {
        updateTrafficLight(parseInt(e.target.value));
    });

    // Initialize Semáforo
    updateTrafficLight(parseInt(qualityRange.value));

    // ── File Selection & Drag-and-Drop ────────────────────────────────────────

    btnSelectFiles.addEventListener('click', () => fileInput.click());
    btnSelectFolder.addEventListener('click', () => folderInput.click());

    fileInput.addEventListener('change', (e) => handleFileSelection(e.target.files));
    folderInput.addEventListener('change', (e) => handleFileSelection(e.target.files));

    ['dragenter', 'dragover'].forEach(name => {
        dropZone.addEventListener(name, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropZone.classList.add('drag-over');
        });
    });

    ['dragleave', 'drop'].forEach(name => {
        dropZone.addEventListener(name, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropZone.classList.remove('drag-over');
        });
    });

    dropZone.addEventListener('drop', (e) => {
        const files = e.dataTransfer.files;
        if (files && files.length > 0) {
            handleFileSelection(files);
        }
    });

    function handleFileSelection(files) {
        if (!files || files.length === 0) return;

        for (let i = 0; i < files.length; i++) {
            stagedFiles.push(files[i]);
        }

        renderStagedQueue();
    }

    function renderStagedQueue() {
        if (stagedFiles.length === 0) {
            stagedSection.classList.add('hidden');
            return;
        }

        stagedCount.textContent = stagedFiles.length;
        stagedPreviewGrid.innerHTML = '';

        stagedFiles.forEach((file, index) => {
            const card = document.createElement('div');
            card.className = 'staged-card';

            const thumb = document.createElement('img');
            thumb.className = 'staged-thumb';
            thumb.alt = 'Preview';

            if (file.type.startsWith('image/')) {
                thumb.src = URL.createObjectURL(file);
            } else {
                thumb.src = 'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="%236C63FF" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>';
            }

            const details = document.createElement('div');
            details.className = 'staged-details';
            details.innerHTML = `
                <span class="staged-name" title="${file.name}">${file.name}</span>
                <span class="staged-size">${formatBytes(file.size)}</span>
            `;

            const btnRemove = document.createElement('button');
            btnRemove.className = 'staged-remove';
            btnRemove.innerHTML = '&times;';
            btnRemove.title = 'Quitar de la lista';
            btnRemove.addEventListener('click', () => {
                stagedFiles.splice(index, 1);
                renderStagedQueue();
            });

            card.appendChild(thumb);
            card.appendChild(details);
            card.appendChild(btnRemove);
            stagedPreviewGrid.appendChild(card);
        });

        stagedSection.classList.remove('hidden');
        btnProcessAll.textContent = `⚡ Procesar ${stagedFiles.length} Imagen(es)`;
        stagedSection.scrollIntoView({ behavior: 'smooth' });
    }

    btnClearStaged.addEventListener('click', () => {
        stagedFiles = [];
        fileInput.value = '';
        folderInput.value = '';
        renderStagedQueue();
        resultsSection.classList.add('hidden');
    });

    // ── Step 3: Process Images Request ────────────────────────────────────────

    btnProcessAll.addEventListener('click', async () => {
        if (stagedFiles.length === 0) return;

        progressCard.classList.remove('hidden');
        progressStatus.textContent = `Enviando y procesando ${stagedFiles.length} imagen(es)...`;
        progressPercent.textContent = '10%';
        progressFill.style.width = '10%';

        const formData = new FormData();
        stagedFiles.forEach(file => {
            formData.append('files', file);
        });
        formData.append('quality', qualityRange.value);
        formData.append('size_preset', sizePreset.value);

        try {
            let currentProgress = 10;
            const progressTimer = setInterval(() => {
                if (currentProgress < 88) {
                    currentProgress += Math.floor(Math.random() * 12) + 4;
                    if (currentProgress > 88) currentProgress = 88;
                    progressPercent.textContent = `${currentProgress}%`;
                    progressFill.style.width = `${currentProgress}%`;
                }
            }, 300);

            const response = await fetch('/api/convert', {
                method: 'POST',
                body: formData
            });

            clearInterval(progressTimer);

            if (!response.ok) {
                const errData = await response.json();
                throw new Error(errData.detail || 'Error en la conversión');
            }

            const data = await response.json();

            progressPercent.textContent = '100%';
            progressFill.style.width = '100%';

            setTimeout(() => {
                progressCard.classList.add('hidden');
                displayResults(data);
            }, 400);

        } catch (error) {
            alert(`Error al procesar las imágenes: ${error.message}`);
            progressCard.classList.add('hidden');
        }
    });

    // ── Display Conversion Results with Enhanced Wide Cards & Highlight ────────

    function displayResults(data) {
        const { stats, results, session_id } = data;

        // Populate Stats Bar
        statTotal.textContent = stats.total;
        statOrig.textContent = stats.total_original_str;
        statConv.textContent = stats.total_converted_str;
        statSavings.textContent = `${stats.total_savings_percent}% (-${stats.total_savings_str})`;

        // Set ZIP download link
        btnDownloadZip.href = `/api/download-zip/${session_id}`;

        // Populate Results Cards Grid (Wide layout with prominent reduction highlight)
        cardsGrid.innerHTML = '';
        results.forEach(item => {
            const card = document.createElement('div');
            card.className = 'image-card-wide glass-card';

            if (item.success) {
                const resizedBadge = item.was_resized ? ' · Escalada' : '';
                const dimStr = item.final_dimensions ? ` (${item.final_dimensions[0]}x${item.final_dimensions[1]}px)` : '';

                card.innerHTML = `
                    <!-- Left: Thumbnail + Title + Info -->
                    <div class="card-left">
                        <img src="${item.thumbnail_url || 'data:image/svg+xml;utf8,<svg xmlns=\'http://www.w3.org/2000/svg\' width=\'50\' height=\'50\' viewBox=\'0 0 24 24\' fill=\'none\' stroke=\'%236C63FF\'><rect x=\'3\' y=\'3\' width=\'18\' height=\'18\' rx=\'2\'/><circle cx=\'8.5\' cy=\'8.5\' r=\'1.5\'/><polyline points=\'21 15 16 10 5 21\'/></svg>'}" alt="Thumbnail" class="card-thumb-large">
                        <div class="card-details">
                            <span class="card-filename-large" title="${item.original_name}">${item.original_name}</span>
                            <span class="card-meta-tag">WebP Q${item.final_quality}${resizedBadge}${dimStr}</span>
                        </div>
                    </div>

                    <!-- Center: Highlighted Size Comparison Box -->
                    <div class="card-size-comparison-box">
                        <div class="size-item">
                            <span class="size-label">Peso Original</span>
                            <span class="size-old">${item.original_size_str}</span>
                        </div>

                        <span class="size-arrow">→</span>

                        <div class="size-item">
                            <span class="size-label">Peso Optimizado</span>
                            <span class="size-new">${item.converted_size_str}</span>
                        </div>

                        <div class="savings-pill">
                            <span class="savings-pill-icon">🔥</span>
                            <span>-${item.savings_percent}% (${item.savings_bytes_str} menos)</span>
                        </div>
                    </div>

                    <!-- Right: Download Button -->
                    <div class="card-right">
                        <a href="${item.download_url}" class="btn btn-download" download>
                            ⬇️ Descargar WebP
                        </a>
                    </div>
                `;
            } else {
                card.innerHTML = `
                    <div class="card-left">
                        <div class="card-thumb-large" style="display:flex;align-items:center;justify-content:center;color:#F43F5E;font-size:2rem">⚠️</div>
                        <div class="card-details">
                            <span class="card-filename-large" title="${item.original_name}">${item.original_name}</span>
                            <span style="color:#F43F5E;font-size:0.8rem">${item.error}</span>
                        </div>
                    </div>
                `;
            }
            cardsGrid.appendChild(card);
        });

        resultsSection.classList.remove('hidden');
        resultsSection.scrollIntoView({ behavior: 'smooth' });
    }
});
