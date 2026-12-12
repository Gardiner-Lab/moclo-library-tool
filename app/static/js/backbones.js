/**
 * Backbones JavaScript
 * Handles backbone upload, listing, and management
 */

let allBackbones = [];
let filteredBackbones = [];
let searchQuery = '';

/**
 * Initialize the backbones page
 */
async function initBackbones() {
    // Ensure modal is hidden on page load
    const modal = document.getElementById('backboneDetailModal');
    if (modal) {
        modal.style.display = 'none';
    }
    
    // Set up event listeners
    document.getElementById('uploadForm').addEventListener('submit', handleUpload);
    document.getElementById('searchInput').addEventListener('input', handleSearch);
    document.getElementById('backboneFile').addEventListener('change', handleFileSelect);

    // Load backbones, and again when the tab comes back into view
    await loadBackbones();
    reloadWhenShown(() => loadBackbones({ quiet: true }));
}

/**
 * Handle file selection
 */
function handleFileSelect(event) {
    const file = event.target.files[0];
    const errorElement = document.getElementById('backboneFileError');
    
    errorElement.style.display = 'none';
    
    if (file) {
        // Validate file type
        const validExtensions = ['.gb', '.gbk', '.genbank', '.dna'];
        const fileName = file.name.toLowerCase();
        const isValid = validExtensions.some(ext => fileName.endsWith(ext));
        
        if (!isValid) {
            errorElement.textContent = 'Please select a GenBank (.gb, .gbk, .genbank) or SnapGene (.dna) file';
            errorElement.style.display = 'block';
            event.target.value = '';
            return;
        }
        
        // Auto-fill name if empty
        const nameInput = document.getElementById('backboneName');
        if (!nameInput.value) {
            const baseName = file.name.replace(/\.(gb|gbk|genbank|dna)$/i, '');
            nameInput.value = baseName;
        }
    }
}

/**
 * Handle backbone upload
 */
async function handleUpload(event) {
    event.preventDefault();
    
    const form = event.target;
    const button = document.getElementById('uploadBtn');
    const fileInput = document.getElementById('backboneFile');
    
    // Validate file
    if (!fileInput.files || fileInput.files.length === 0) {
        showError('backboneFileError', 'Please select a file');
        return;
    }
    
    // Clear errors
    clearAllErrors(form);
    
    // Set loading state
    setButtonLoading(button, true);
    
    try {
        // Create form data
        const formData = new FormData(form);
        
        // Upload backbone
        const response = await fetch('/api/backbones', {
            method: 'POST',
            credentials: 'same-origin',
            body: formData
        });
        
        const data = await response.json();
        
        if (!response.ok) {
            throw new Error(data.message || data.error || 'Upload failed');
        }
        
        showFlashMessage('Backbone uploaded successfully!', 'success');
        
        // Reset form
        form.reset();
        
        // Reload backbones
        await loadBackbones();
        
    } catch (error) {
        showError('backboneFileError', error.message);
        showFlashMessage(error.message, 'error');
    } finally {
        setButtonLoading(button, false);
    }
}

/**
 * Load all backbones. Quiet (a reload behind the page, after an edit or on coming back to the tab):
 * no spinner, and a failure leaves the list as it was. The search typed is kept either way.
 */
async function loadBackbones({ quiet = false } = {}) {
    const container = document.getElementById('backbonesContainer');
    const loadingState = document.getElementById('loadingState');
    const errorState = document.getElementById('errorState');
    const emptyState = document.getElementById('emptyState');
    
    // Show loading, hide others
    if (!quiet) {
        container.style.display = 'none';
        loadingState.style.display = 'flex';
        errorState.style.display = 'none';
        emptyState.style.display = 'none';
    }
    
    try {
        const response = await apiRequest('/api/backbones');
        allBackbones = response.backbones || [];
        
        // Hide loading
        loadingState.style.display = 'none';
        errorState.style.display = 'none';
        
        if (allBackbones.length === 0) {
            container.style.display = 'none';
            emptyState.style.display = 'block';
        } else {
            emptyState.style.display = 'none';
            container.style.display = 'grid';
            applyFilter();
        }
        
    } catch (error) {
        if (quiet) return;
        loadingState.style.display = 'none';
        errorState.style.display = 'block';
        errorState.querySelector('.error-message').textContent = `Failed to load backbones: ${error.message}`;
    }
}

/**
 * Handle search input
 */
function handleSearch(event) {
    searchQuery = event.target.value.toLowerCase().trim();
    applyFilter();
}

/**
 * Calculate search relevance score for a backbone
 */
function calculateRelevanceScore(backbone, query) {
    if (!query) return 0;
    
    let score = 0;
    const lowerQuery = query.toLowerCase();
    
    // Helper function to check field match
    const checkField = (value, exactWeight, partialWeight) => {
        if (!value) return 0;
        const lowerValue = String(value).toLowerCase();
        if (lowerValue === lowerQuery) return exactWeight;
        if (lowerValue.includes(lowerQuery)) return partialWeight;
        // Fuzzy match: check if query words are in value
        const queryWords = lowerQuery.split(/\s+/);
        const matchedWords = queryWords.filter(word => lowerValue.includes(word));
        if (matchedWords.length > 0) {
            return (matchedWords.length / queryWords.length) * (partialWeight * 0.5);
        }
        return 0;
    };
    
    // High priority fields (exact match = 100, partial = 50)
    score += checkField(backbone.name, 100, 50);
    score += checkField(backbone.plasmid_id, 100, 50);
    
    // Medium priority fields (exact match = 80, partial = 30)
    score += checkField(backbone.level, 80, 30);
    score += checkField(backbone.unit, 80, 30);
    score += checkField(backbone.overhang_5prime, 80, 30);
    score += checkField(backbone.overhang_3prime, 80, 30);
    
    // Lower priority fields (exact match = 60, partial = 20)
    score += checkField(backbone.description, 60, 20);
    score += checkField(backbone.antibiotic, 60, 20);
    score += checkField(backbone.contributor, 60, 20);
    score += checkField(backbone.donor_organism, 60, 20);
    score += checkField(backbone.lab_source, 60, 20);
    score += checkField(backbone.location_80, 60, 20);
    score += checkField(backbone.location_96_plate, 60, 20);
    score += checkField(backbone.ori_ecoli, 60, 20);
    score += checkField(backbone.ori_agro, 60, 20);
    score += checkField(backbone.host_strain, 60, 20);
    score += checkField(backbone.reference, 60, 20);
    score += checkField(backbone.comments, 60, 20);
    
    // Very low priority (exact match = 40, partial = 10)
    score += checkField(backbone.id, 40, 10);
    
    return score;
}

/**
 * Apply search filter with relevance ranking
 */
function applyFilter() {
    if (!searchQuery) {
        filteredBackbones = [...allBackbones];
    } else {
        // Calculate scores and filter
        const scoredBackbones = allBackbones.map(backbone => ({
            backbone,
            score: calculateRelevanceScore(backbone, searchQuery)
        }));
        
        // Filter out zero scores and sort by score (highest first)
        filteredBackbones = scoredBackbones
            .filter(item => item.score > 0)
            .sort((a, b) => b.score - a.score)
            .map(item => item.backbone);
    }
    renderBackbones();
}

/**
 * Render backbones list
 */
/**
 * Wire the card buttons once, on the container. The cards themselves are replaced on every
 * search and refresh, so a listener per button would have to be re-attached each time;
 * the container survives, so one delegated listener serves every card it will ever hold.
 */
function wireBackboneCardActions(container) {
    if (container.dataset.actionsWired) return;
    container.dataset.actionsWired = '1';
    container.addEventListener('click', (event) => {
        const button = event.target.closest('[data-action]');
        if (!button || !container.contains(button)) return;
        const card = button.closest('.backbone-card');
        if (!card) return;
        const id = card.dataset.backboneId;
        switch (button.dataset.action) {
            case 'view':
                viewBackbone(id);
                break;
            case 'compatible':
                viewCompatibleCassettes(id);
                break;
            case 'delete':
                deleteBackbone(id, card.dataset.backboneName || '');
                break;
        }
    });
}

function renderBackbones() {
    const container = document.getElementById('backbonesContainer');
    const emptyState = document.getElementById('emptyState');

    wireBackboneCardActions(container);
    container.innerHTML = '';

    if (filteredBackbones.length === 0) {
        container.style.display = 'none';
        emptyState.style.display = 'block';
        if (allBackbones.length > 0) {
            emptyState.querySelector('p').textContent = 'No backbones match your search.';
        }
        return;
    }
    
    container.style.display = 'grid';
    emptyState.style.display = 'none';
    
    filteredBackbones.forEach(backbone => {
        const card = createBackboneCard(backbone);
        container.appendChild(card);
    });
}

/**
 * Create a backbone card element
 */
function createBackboneCard(backbone) {
    const card = document.createElement('div');
    card.className = 'backbone-card';
    
    // A "slot" is one place a cassette drops into, worked out from the overhang pairs found in
    // the backbone's sequence. None found reads as "no slots found" rather than a bare "0 slots",
    // which looked like a property of the vector instead of something to go and fix.
    const slots = backbone.cassette_slots;
    const slotsText = slots === 1 ? '1 cassette slot'
        : slots > 1 ? `${slots} cassette slots`
        : 'no slots found';
    const slotsHelp = slots > 0
        ? `Takes ${slots} cassette${slots === 1 ? '' : 's'}, one per pair of overhangs found in its sequence`
        : 'No overhang pairs were found in the sequence of this backbone, so nothing can be assembled into it yet. '
          + 'An admin can re-scan overhangs from the top of this page.';
    
    // Build badges
    let badges = `
        <span class="badge ${slots > 0 ? 'badge-primary' : 'badge-muted'}" title="${escapeHtml(slotsHelp)}">${slotsText}</span>
        <span class="badge badge-secondary">${escapeHtml(backbone.size)} bp</span>
    `;

    if (backbone.level) {
        badges += `<span class="badge badge-info">Level ${escapeHtml(backbone.level)}</span>`;
    }

    if (backbone.antibiotic) {
        badges += `<span class="badge badge-warning">${escapeHtml(backbone.antibiotic)}</span>`;
    }

    // Build metadata section. One row per fact, so the labels line up in a column instead of
    // the whole lot running together on one line.
    const metaRow = (label, value) => `
        <div class="meta-item">
            <span class="meta-label">${escapeHtml(label)}</span>
            <span class="meta-value">${escapeHtml(value)}</span>
        </div>
    `;

    let metaItems = metaRow('Created', formatDate(backbone.created_at));

    if (backbone.plasmid_id) {
        metaItems += metaRow('Plasmid ID', backbone.plasmid_id);
    }

    if (backbone.ori_ecoli) {
        metaItems += metaRow('Ori (E. coli)', backbone.ori_ecoli);
    }

    if (backbone.ori_agro && backbone.ori_agro !== '-') {
        metaItems += metaRow('Ori (Agro)', backbone.ori_agro);
    }

    if (backbone.location_80) {
        metaItems += metaRow('Location', `Freezer ${backbone.location_80}`);
    }
    
    card.innerHTML = `
        <div class="backbone-card-header">
            <h3>${escapeHtml(backbone.name)}</h3>
            <div class="backbone-card-badges">
                ${badges}
            </div>
        </div>
        <div class="backbone-card-body">
            <p class="backbone-description">${escapeHtml(backbone.description || 'No description')}</p>
            <div class="backbone-meta">
                ${metaItems}
            </div>
        </div>
        <div class="backbone-card-actions">
            <button class="btn btn-sm btn-primary" data-action="view">
                View Details
            </button>
            <button class="btn btn-sm btn-secondary" data-action="compatible">
                Compatible Cassettes
            </button>
            <button class="btn btn-sm btn-quiet-danger" data-action="delete">
                Delete
            </button>
        </div>
    `;

    // The name and id travel on the card as data, read by the delegated listener on the
    // container. They used to be pasted into an onclick="" as JavaScript string literals,
    // where escapeHtml turned an apostrophe into &#39; -- which the attribute decodes back
    // to ' BEFORE the script is parsed, so a backbone called "Mary's vector" broke its own
    // buttons, and a crafted name was running in a script context rather than a text one.
    // Set through dataset, so no escaping is involved anywhere.
    card.dataset.backboneId = backbone.id;
    card.dataset.backboneName = backbone.name == null ? '' : backbone.name;

    return card;
}

/**
 * View backbone details
 */
async function viewBackbone(backboneId) {
    try {
        const response = await apiRequest(`/api/backbones/${backboneId}`);
        showBackboneModal(response);
    } catch (error) {
        showFlashMessage(`Failed to load backbone: ${error.message}`, 'error');
    }
}

/**
 * Show backbone detail modal
 */
function showBackboneModal(backbone) {
    const modal = document.getElementById('backboneDetailModal');
    const nameElement = document.getElementById('modalBackboneName');
    const detailsElement = document.getElementById('backboneDetailContent');
    
    // Ensure modal exists
    if (!modal || !nameElement || !detailsElement) {
        console.error('Modal elements not found');
        return;
    }
    
    nameElement.textContent = backbone.name;
    
    // Add download button to modal header
    const modalHeader = modal.querySelector('.modal-header');
    let downloadBtn = document.getElementById('downloadBackboneBtn');
    if (downloadBtn) {
        downloadBtn.remove();
    }
    
    downloadBtn = document.createElement('button');
    downloadBtn.id = 'downloadBackboneBtn';
    downloadBtn.className = 'btn btn-primary btn-sm';
    downloadBtn.textContent = 'Download GenBank';
    downloadBtn.onclick = (e) => {
        e.stopPropagation();
        downloadBackboneGenBank(backbone.id);
    };
    modalActionsBar(modalHeader).appendChild(downloadBtn);

    // The same, as a SnapGene file
    document.getElementById('downloadBackboneSnapGeneBtn')?.remove();
    const snapGeneBtn = document.createElement('button');
    snapGeneBtn.id = 'downloadBackboneSnapGeneBtn';
    snapGeneBtn.className = 'btn btn-secondary btn-sm';
    snapGeneBtn.textContent = 'Download SnapGene';
    snapGeneBtn.onclick = (e) => {
        e.stopPropagation();
        downloadBackboneGenBank(backbone.id, 'snapgene');
    };
    modalActionsBar(modalHeader).appendChild(snapGeneBtn);
    
    // Build details HTML
    let html = `
        <div class="detail-section">
            <h3>Basic Information</h3>
            <div class="detail-grid">
                <div class="detail-item">
                    <span class="detail-label">Size:</span>
                    <span class="detail-value">${backbone.size} bp</span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Cassette Slots:</span>
                    <span class="detail-value">${backbone.cassette_slots}</span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Created:</span>
                    <span class="detail-value">${formatDate(backbone.created_at)}</span>
                </div>
                ${backbone.plasmid_id ? `
                <div class="detail-item">
                    <span class="detail-label">Plasmid ID:</span>
                    <span class="detail-value">${backbone.plasmid_id}</span>
                </div>
                ` : ''}
                ${backbone.level ? `
                <div class="detail-item">
                    <span class="detail-label">Level:</span>
                    <span class="detail-value">${backbone.level}</span>
                </div>
                ` : ''}
                ${backbone.antibiotic ? `
                <div class="detail-item">
                    <span class="detail-label">Antibiotic:</span>
                    <span class="detail-value">${backbone.antibiotic}</span>
                </div>
                ` : ''}
                ${backbone.contributor ? `
                <div class="detail-item">
                    <span class="detail-label">Contributor:</span>
                    <span class="detail-value">${escapeHtml(backbone.contributor)}</span>
                </div>
                ` : ''}
                ${backbone.donor_organism ? `
                <div class="detail-item">
                    <span class="detail-label">Donor Organism:</span>
                    <span class="detail-value">${backbone.donor_organism}</span>
                </div>
                ` : ''}
                ${backbone.lab_source ? `
                <div class="detail-item">
                    <span class="detail-label">Lab Source:</span>
                    <span class="detail-value">${escapeHtml(backbone.lab_source)}</span>
                </div>
                ` : ''}
                ${backbone.overhang_5prime ? `
                <div class="detail-item">
                    <span class="detail-label">5' Overhang:</span>
                    <span class="detail-value">${backbone.overhang_5prime}</span>
                </div>
                ` : ''}
                ${backbone.overhang_3prime ? `
                <div class="detail-item">
                    <span class="detail-label">3' Overhang:</span>
                    <span class="detail-value">${backbone.overhang_3prime}</span>
                </div>
                ` : ''}
                ${backbone.reference ? `
                <div class="detail-item">
                    <span class="detail-label">Reference:</span>
                    <span class="detail-value">${backbone.reference}</span>
                </div>
                ` : ''}
                ${backbone.upload_date ? `
                <div class="detail-item">
                    <span class="detail-label">Upload Date:</span>
                    <span class="detail-value">${backbone.upload_date}</span>
                </div>
                ` : ''}
                ${backbone.ori_ecoli ? `
                <div class="detail-item">
                    <span class="detail-label">Ori (E. coli):</span>
                    <span class="detail-value">${backbone.ori_ecoli}</span>
                </div>
                ` : ''}
                ${backbone.ori_agro && backbone.ori_agro !== '-' ? `
                <div class="detail-item">
                    <span class="detail-label">Ori (Agro):</span>
                    <span class="detail-value">${backbone.ori_agro}</span>
                </div>
                ` : ''}
                ${backbone.host_strain ? `
                <div class="detail-item">
                    <span class="detail-label">Host Strain:</span>
                    <span class="detail-value">${backbone.host_strain}</span>
                </div>
                ` : ''}
                ${backbone.location_80 ? `
                <div class="detail-item">
                    <span class="detail-label">Location (80-box):</span>
                    <span class="detail-value">${backbone.location_80}</span>
                </div>
                ` : ''}
                ${backbone.location_96_plate ? `
                <div class="detail-item">
                    <span class="detail-label">Location (96-plate):</span>
                    <span class="detail-value">${backbone.location_96_plate}</span>
                </div>
                ` : ''}
            </div>
            ${backbone.description ? `<p class="detail-description long-text">${escapeHtml(backbone.description)}</p>` : ''}
        </div>
    `;
    
    // Cassette slots. Each entry is a slot -- a PAIR of cut sites with the insert between
    // them -- not a single site, so there is no slot.position or slot.strand to show. The two
    // positions live under site_5prime/site_3prime, and only one of the two scanners fills in
    // a top-level enzyme, so fall back to the site's own.
    if (backbone.restriction_sites && backbone.restriction_sites.length > 0) {
        html += `
            <div class="detail-section">
                <h3>Cassette Slots (${backbone.restriction_sites.length})</h3>
                <div class="slots-list">
        `;

        backbone.restriction_sites.forEach((slot, i) => {
            const five = slot.site_5prime || {};
            const three = slot.site_3prime || {};
            const enzyme = slot.enzyme || five.enzyme || three.enzyme;
            const oh5 = slot.expected_overhang_5prime || slot.overhang_5prime;
            const oh3 = slot.expected_overhang_3prime || slot.overhang_3prime;
            const cut = (site) => site.position == null
                ? null
                : escapeHtml(site.position) + (site.strand ? ` <span class="slot-strand">(${escapeHtml(site.strand)})</span>` : '');
            const cuts = [cut(five), cut(three)].filter(Boolean);

            html += `
                <div class="slot-item">
                    <div class="slot-head">
                        <span class="badge badge-primary">Slot ${escapeHtml(slot.slot_number != null ? slot.slot_number : i + 1)}</span>
                        ${enzyme ? `<span class="badge badge-secondary">${escapeHtml(enzyme)}</span>` : ''}
                    </div>
                    <div class="slot-facts">
                        ${oh5 ? `<div><span class="slot-label">5&prime; overhang</span><code>${escapeHtml(oh5)}</code></div>` : ''}
                        ${oh3 ? `<div><span class="slot-label">3&prime; overhang</span><code>${escapeHtml(oh3)}</code></div>` : ''}
                        ${cuts.length ? `<div><span class="slot-label">Cut ${cuts.length > 1 ? 'sites' : 'site'}</span>${cuts.join(' and ')}</div>` : ''}
                        ${slot.insertion_start != null && slot.insertion_end != null
                            ? `<div><span class="slot-label">Cassette sits at</span>${escapeHtml(slot.insertion_start)}&ndash;${escapeHtml(slot.insertion_end)}`
                              + `${slot.insertion_length != null ? ` <span class="slot-strand">(${escapeHtml(slot.insertion_length)} bp replaced)</span>` : ''}</div>`
                            : ''}
                    </div>
                </div>
            `;
        });

        html += `
                </div>
            </div>
        `;
    }

    // Features
    if (backbone.genbank_data && backbone.genbank_data.features && backbone.genbank_data.features.length > 0) {
        // Folded away unless short, so the buttons under the list stay within reach.
        html += `
            <div class="detail-section">
                <details class="feature-fold"${backbone.genbank_data.features.length <= 8 ? ' open' : ''}>
                    <summary><h3>Features <span class="fold-count">${backbone.genbank_data.features.length}</span></h3></summary>
                <div class="features-list">
        `;
        
        // Show all features
        backbone.genbank_data.features.forEach(feature => {
            html += `
                <div class="feature-item">
                    <span class="feature-type">${escapeHtml(feature.type)}</span>
                    <span class="feature-label">${escapeHtml(feature.label || 'Unnamed')}</span>
                    <span class="feature-position">${escapeHtml(feature.start)}-${escapeHtml(feature.end)}</span>
                </div>
            `;
        });
        
        html += `
                </div>
                </details>
            </div>
        `;
    }
    
    // Add Edit button for user's own backbones
    html += `
        <div class="detail-section">
            <button class="btn btn-primary" onclick="editBackbone('${backbone.id}')">
                <img class="tt-glyph" src="/static/trellis/glyphs/pencil.svg" alt=""> Edit Metadata
            </button>
        </div>
    `;
    
    detailsElement.innerHTML = html;
    
    // Store backbone data for editing
    window.currentBackbone = backbone;
    
    // Show modal with a slight delay to ensure content is rendered
    setTimeout(() => {
        modal.style.display = 'block';
    }, 10);
}

/**
 * Close backbone modal
 */
function closeBackboneModal() {
    const modal = document.getElementById('backboneDetailModal');
    if (modal) {
        modal.style.display = 'none';
    }
}

/**
 * View compatible cassettes
 */
async function viewCompatibleCassettes(backboneId) {
    const modal = document.getElementById('compatibleCassettesModal');
    const content = document.getElementById('compatibleCassettesContent');
    
    // Show modal with loading state
    modal.style.display = 'block';
    content.innerHTML = '<div class="loading-spinner">Loading compatible cassettes...</div>';
    
    try {
        const response = await apiRequest(`/api/backbones/${backboneId}/compatible-cassettes`);
        
        // Get backbone name for title
        const backbone = allBackbones.find(b => b.id === backboneId);
        const backboneName = backbone ? backbone.name : 'Backbone';
        document.getElementById('modalCompatibleTitle').textContent = 
            `Compatible Cassettes for ${backboneName}`;
        
        if (response.count === 0) {
            content.innerHTML = `
                <div class="empty-state">
                    <p>No compatible cassettes found for this backbone.</p>
                    <p class="text-muted">Create cassettes with matching overhangs to see them here.</p>
                </div>
            `;
            return;
        }
        
        // Display compatible cassettes
        showCompatibleCassettesList(response.compatible_cassettes);
        
    } catch (error) {
        content.innerHTML = `
            <div class="error-state">
                <p class="error-message">Failed to load compatible cassettes: ${escapeHtml(error.message)}</p>
                <button class="btn btn-primary" onclick="viewCompatibleCassettes('${backboneId}')">
                    Try Again
                </button>
            </div>
        `;
    }
}

/**
 * Show compatible cassettes list
 */
function showCompatibleCassettesList(cassettes) {
    const content = document.getElementById('compatibleCassettesContent');
    
    let html = `
        <div class="detail-section">
            <p class="text-muted" style="margin-bottom: 1rem;">
                Found ${cassettes.length} compatible cassette${cassettes.length !== 1 ? 's' : ''}
            </p>
            <div class="cassettes-list">
    `;
    
    cassettes.forEach(item => {
        const cassette = item.cassette;
        const compatibility = item.compatibility;
        
        // Extract overhangs from sequence
        const overhang5 = cassette.assembled_sequence ? 
            cassette.assembled_sequence.substring(0, 4) : 'N/A';
        const overhang3 = cassette.assembled_sequence ? 
            cassette.assembled_sequence.substring(cassette.assembled_sequence.length - 4) : 'N/A';
        
        html += `
            <div class="cassette-compat-item">
                <div class="cassette-compat-header">
                    <h4>${escapeHtml(cassette.name)}</h4>
                    <span class="badge badge-success">Score: ${compatibility.score}</span>
                </div>
                <div class="cassette-compat-body">
                    <div class="cassette-compat-info">
                        <div class="info-row">
                            <span class="info-label">Length:</span>
                            <span class="info-value">${cassette.length || cassette.assembled_sequence.length} bp</span>
                        </div>
                        <div class="info-row">
                            <span class="info-label">Overhangs:</span>
                            <span class="info-value">5' ${overhang5} → 3' ${overhang3}</span>
                        </div>
                        <div class="info-row">
                            <span class="info-label">Compatibility:</span>
                            <span class="info-value">${escapeHtml(compatibility.reason)}</span>
                        </div>
                        ${compatibility.matching_slots && compatibility.matching_slots.length > 0 ? `
                        <div class="info-row">
                            <span class="info-label">Matching Slots:</span>
                            <span class="info-value">${compatibility.matching_slots.join(', ')}</span>
                        </div>
                        ` : ''}
                    </div>
                    <div class="cassette-compat-image">
                        <img src="/api/visualize/cassette/${cassette.id}" 
                             alt="${escapeHtml(cassette.name)}"
                             onerror="this.style.display='none'"
                             style="max-width: 100%; height: auto; max-height: 80px;">
                    </div>
                </div>
            </div>
        `;
    });
    
    html += `
            </div>
        </div>
    `;
    
    content.innerHTML = html;
}

/**
 * Close compatible cassettes modal
 */
function closeCompatibleCassettes() {
    const modal = document.getElementById('compatibleCassettesModal');
    if (modal) {
        modal.style.display = 'none';
    }
}

/**
 * Escape HTML to prevent XSS
 */
function escapeHtml(text) {
    const div = document.createElement('div');
    // A missing value reads as nothing, not as the word "undefined".
    div.textContent = text == null ? '' : String(text);
    return div.innerHTML;
}

/**
 * Delete backbone
 */
async function deleteBackbone(backboneId, backboneName) {
    if (!confirm(`Are you sure you want to delete "${backboneName}"? This action cannot be undone.`)) {
        return;
    }
    
    try {
        await apiRequest(`/api/backbones/${backboneId}`, {
            method: 'DELETE'
        });
        
        showFlashMessage('Backbone deleted successfully', 'success');
        await loadBackbones();
        
    } catch (error) {
        showFlashMessage(`Failed to delete backbone: ${error.message}`, 'error');
    }
}

/**
 * Format date for display
 */
function formatDate(dateString) {
    return euDate(dateString, true);
}

// Export functions for use in HTML
window.initBackbones = initBackbones;
window.viewBackbone = viewBackbone;
window.closeBackboneModal = closeBackboneModal;
window.closeBackboneDetail = closeBackboneModal; // Alias for template
window.viewCompatibleCassettes = viewCompatibleCassettes;
window.closeCompatibleCassettes = closeCompatibleCassettes;
window.deleteBackbone = deleteBackbone;

/**
 * Open edit backbone modal
 */
function editBackbone(backboneId) {
    const backbone = window.currentBackbone;
    
    if (!backbone) {
        console.error('No backbone data available');
        return;
    }
    
    // Populate form
    document.getElementById('editBackboneId').value = backbone.id;
    document.getElementById('editName').value = backbone.name || '';
    document.getElementById('editDescription').value = backbone.description || '';
    document.getElementById('editPlasmidId').value = backbone.plasmid_id || '';
    document.getElementById('editLevel').value = backbone.level || '';
    document.getElementById('editUnit').value = backbone.unit || '';
    document.getElementById('editAntibiotic').value = backbone.antibiotic || '';
    document.getElementById('editOriEcoli').value = backbone.ori_ecoli || '';
    document.getElementById('editOriAgro').value = backbone.ori_agro || '';
    document.getElementById('editHostStrain').value = backbone.host_strain || '';
    document.getElementById('editContributor').value = backbone.contributor || '';
    document.getElementById('editDonorOrganism').value = backbone.donor_organism || '';
    document.getElementById('editLabSource').value = backbone.lab_source || '';
    document.getElementById('editReference').value = backbone.reference || '';
    document.getElementById('editLocation80').value = backbone.location_80 || '';
    document.getElementById('editLocation96').value = backbone.location_96_plate || '';
    document.getElementById('editComments').value = backbone.comments || '';
    
    // Close detail modal
    closeBackboneModal();
    
    // Show edit modal
    document.getElementById('editBackboneModal').style.display = 'block';
}

/**
 * Close edit backbone modal
 */
function closeEditBackbone() {
    document.getElementById('editBackboneModal').style.display = 'none';
}

/**
 * Handle edit form submission
 */
document.addEventListener('DOMContentLoaded', () => {
    const editForm = document.getElementById('editBackboneForm');
    
    if (editForm) {
        editForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const backboneId = document.getElementById('editBackboneId').value;
            
            // Collect form data
            const data = {
                name: document.getElementById('editName').value,
                description: document.getElementById('editDescription').value,
                plasmid_id: document.getElementById('editPlasmidId').value || null,
                level: document.getElementById('editLevel').value || null,
                unit: document.getElementById('editUnit').value || null,
                antibiotic: document.getElementById('editAntibiotic').value || null,
                ori_ecoli: document.getElementById('editOriEcoli').value || null,
                ori_agro: document.getElementById('editOriAgro').value || null,
                host_strain: document.getElementById('editHostStrain').value || null,
                contributor: document.getElementById('editContributor').value || null,
                donor_organism: document.getElementById('editDonorOrganism').value || null,
                lab_source: document.getElementById('editLabSource').value || null,
                reference: document.getElementById('editReference').value || null,
                location_80: document.getElementById('editLocation80').value || null,
                location_96_plate: document.getElementById('editLocation96').value || null,
                comments: document.getElementById('editComments').value || null
            };
            
            try {
                const response = await fetch(`/api/backbones/${backboneId}`, {
                    method: 'PUT',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify(data)
                });
                
                const result = await response.json();
                
                if (response.ok) {
                    showFlashMessage('Backbone updated successfully', 'success');
                    closeEditBackbone();
                    // Bring the list up to date. Not initBackbones(): that adds the page's listeners
                    // again, so each edit made the next upload go twice.
                    loadBackbones({ quiet: true });
                } else {
                    showFlashMessage(result.message || 'Failed to update backbone', 'error');
                }
            } catch (error) {
                console.error('Error updating backbone:', error);
                showFlashMessage('Error updating backbone', 'error');
            }
        });
    }
});

// Export edit functions
window.editBackbone = editBackbone;
window.closeEditBackbone = closeEditBackbone;

/**
 * Download backbone as a GenBank file, or a SnapGene (.dna) file with format 'snapgene'
 */
function downloadBackboneGenBank(backboneId, format = 'genbank') {
    // Create a temporary link and trigger download
    const link = document.createElement('a');
    link.href = `/api/backbones/${backboneId}/download/${format}`;
    link.download = '';  // Filename will be set by server
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
}
