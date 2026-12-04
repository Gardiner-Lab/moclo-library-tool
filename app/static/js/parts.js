/**
 * Parts Browser JavaScript
 * Handles parts listing, filtering, search, and detail view
 */

let allParts = [];
let filteredParts = [];
let currentFilter = { type: '', level: '', search: '' };

/**
 * Initialize the parts browser
 */
async function initPartsBrowser() {
    // Set up event listeners
    document.getElementById('searchInput').addEventListener('input', handleSearch);
    document.getElementById('typeFilter').addEventListener('change', handleTypeFilter);
    document.getElementById('levelFilter').addEventListener('change', handleLevelFilter);
    document.getElementById('clearFilters').addEventListener('click', clearFilters);
    document.getElementById('closeModal').addEventListener('click', closeModal);
    document.getElementById('retryButton').addEventListener('click', loadParts);
    
    // Close modal when clicking overlay
    document.querySelector('.modal-overlay').addEventListener('click', closeModal);

    // Load parts
    await loadParts();
}

/**
 * Load all parts from the API
 */
async function loadParts() {
    showLoading();
    hideError();

    try {
        const response = await apiRequest('/api/parts');
        allParts = response.parts || [];
        filteredParts = [...allParts];
        renderParts();
    } catch (error) {
        showError(error.message || 'Failed to load parts');
    }
}

/**
 * Handle search input
 */
function handleSearch(event) {
    currentFilter.search = event.target.value.toLowerCase().trim();
    applyFilters();
}

/**
 * Handle type filter change
 */
function handleTypeFilter(event) {
    currentFilter.type = event.target.value;
    applyFilters();
}

/**
 * Handle level filter change
 */
function handleLevelFilter(event) {
    currentFilter.level = event.target.value;
    applyFilters();
}

/**
 * Calculate search relevance score for a part
 */
function calculateRelevanceScore(part, query) {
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
    score += checkField(part.name, 100, 50);
    score += checkField(part.plasmid_id, 100, 50);
    
    // Medium priority fields (exact match = 80, partial = 30)
    score += checkField(part.part_type, 80, 30);
    score += checkField(part.unit, 80, 30);
    score += checkField(part.overhang_5prime, 80, 30);
    score += checkField(part.overhang_3prime, 80, 30);
    score += checkField(part.level, 80, 30);
    
    // Lower priority fields (exact match = 60, partial = 20)
    score += checkField(part.description, 60, 20);
    score += checkField(part.antibiotic, 60, 20);
    score += checkField(part.contributor, 60, 20);
    score += checkField(part.donor_organism, 60, 20);
    score += checkField(part.lab_source, 60, 20);
    score += checkField(part.location_80, 60, 20);
    score += checkField(part.location_96_plate, 60, 20);
    score += checkField(part.host_strain, 60, 20);
    score += checkField(part.reference, 60, 20);
    score += checkField(part.comments, 60, 20);
    
    // Very low priority (exact match = 40, partial = 10)
    score += checkField(part.id, 40, 10);
    
    return score;
}

/**
 * Apply current filters to parts list with relevance ranking
 */
function applyFilters() {
    // Start with all parts
    let filtered = allParts;
    
    // Apply type filter
    if (currentFilter.type) {
        filtered = filtered.filter(part => part.part_type === currentFilter.type);
    }
    
    // Apply level filter
    if (currentFilter.level) {
        // Extract numeric level from filter value (e.g., "Level 0" -> "0", "L1" -> "1", "0" -> "0")
        const filterNum = currentFilter.level.replace(/[^0-9]/g, '');
        filtered = filtered.filter(part => {
            // Parts with no level set are treated as Level 0
            const partLevel = part.level || '0';
            const partNum = String(partLevel).replace(/[^0-9]/g, '');
            return partNum === filterNum;
        });
    }

    // Apply search with scoring
    if (currentFilter.search) {
        const scoredParts = filtered.map(part => ({
            part,
            score: calculateRelevanceScore(part, currentFilter.search)
        }));
        
        // Filter out zero scores and sort by score (highest first)
        filteredParts = scoredParts
            .filter(item => item.score > 0)
            .sort((a, b) => b.score - a.score)
            .map(item => item.part);
    } else {
        filteredParts = filtered;
    }

    renderParts();
}

/**
 * Clear all filters
 */
function clearFilters() {
    currentFilter = { type: '', level: '', search: '' };
    document.getElementById('searchInput').value = '';
    document.getElementById('typeFilter').value = '';
    document.getElementById('levelFilter').value = '';
    filteredParts = [...allParts];
    renderParts();
}

/**
 * Render the parts list
 */
function renderParts() {
    hideLoading();
    
    const container = document.getElementById('partsContainer');
    const emptyState = document.getElementById('emptyState');

    if (filteredParts.length === 0) {
        container.style.display = 'none';
        emptyState.style.display = 'block';
        showPartCount();
        return;
    }

    emptyState.style.display = 'none';
    container.style.display = 'grid';
    container.innerHTML = '';
    showPartCount();

    filteredParts.forEach(part => {
        const partCard = createPartCard(part);
        container.appendChild(partCard);
    });
}

/**
 * Say how many parts are shown, and out of how many, so a filter that hides most of the
 * library is obvious rather than looking like the whole library.
 */
function showPartCount() {
    const box = document.getElementById('partCount');
    if (!box) return;
    const shown = filteredParts.length;
    const total = allParts.length;
    if (!total) { box.textContent = ''; return; }
    box.textContent = shown === total
        ? `${total} part${total === 1 ? '' : 's'}`
        : `${shown} of ${total} parts`;
}

/**
 * A written field (a description, or the cloning strategy saved in a part's comments) as it
 * should read: the text as text, never as markup, and its line breaks kept. The strategy the
 * CRISPR designer writes runs to many lines, so anything long is folded away behind its first
 * line and opens on a click; a short note is simply shown.
 */
function longTextBlock(label, text) {
    const value = (text || '').trim();
    if (!value) return '';
    const lines = value.split(/\r?\n/);
    const long = lines.length > 2 || value.length > 180;
    if (!long) {
        return `<div class="detail-item full-width">
                    <span class="detail-label">${escapeHtml(label)}:</span>
                    <span class="detail-value long-text">${escapeHtml(value)}</span>
                </div>`;
    }
    const first = lines.find(l => l.trim()) || lines[0];
    // A line count only tells you how much is hidden when there are several lines. Assembly
    // lineage arrives as two lines of which the second runs to a couple of thousand
    // characters, and calling that "2 lines" made it sound like nothing was folded away.
    const more = lines.length > 2
        ? `${lines.length} lines`
        : `${value.length.toLocaleString()} characters`;
    return `<div class="detail-item full-width">
                <details class="text-fold">
                    <summary>
                        <span class="detail-label">${escapeHtml(label)}:</span>
                        <span class="fold-preview">${escapeHtml(first.trim())}</span>
                        <span class="fold-count">${more}</span>
                    </summary>
                    <div class="detail-value long-text">${escapeHtml(value)}</div>
                </details>
            </div>`;
}

/**
 * Create a part card element
 */
function createPartCard(part) {
    const card = document.createElement('div');
    card.className = 'part-card';
    card.onclick = () => showPartDetails(part.id);

    // Part visualization
    const visualization = document.createElement('div');
    visualization.className = 'part-visualization';
    visualization.innerHTML = `<img src="/api/visualize/part/${escapeHtml(part.id)}" alt="${escapeHtml(part.name)} visualization" onerror="this.style.display='none'">`;

    // Part info
    const info = document.createElement('div');
    info.className = 'part-info';

    // The identifier is already drawn on the diagram above, so the heading is what the part IS
    // and the identifier goes on a quiet line of its own, rather than both being run together
    // into one long heading that different parts cut off at different places.
    const name = document.createElement('h3');
    name.className = 'part-name';
    name.textContent = partHeading(part);
    name.title = `${escapeHtml(part.name)}${part.description ? ' — ' + part.description : ''}`;

    const identifier = document.createElement('div');
    identifier.className = 'part-identifier';
    if (partHeading(part) !== part.name) identifier.textContent = part.name;

    const type = document.createElement('div');
    type.className = 'part-type';
    // The level is what decides where a part can be used, and the browser filters by it, so it is
    // on the card beside the type rather than only in the filter.
    const level = part.level === null || part.level === undefined || part.level === '' ? null : String(part.level);
    const levelBadge = level === null
        ? '<span class="type-badge level-badge level-none" title="No level recorded for this part">Level ?</span>'
        : `<span class="type-badge level-badge level-${level}" title="MoClo level ${level}">Level ${level}</span>`;
    type.innerHTML = `<span class="type-badge type-${part.part_type.toLowerCase()}">${formatPartType(part.part_type)}</span>${levelBadge}`;

    const compatibility = document.createElement('div');
    compatibility.className = 'part-compatibility';
    compatibility.innerHTML = `
        <div class="overhang-info">
            <span class="overhang-label">5':</span>
            <span class="overhang-value">${escapeHtml(part.overhang_5prime)}</span>
        </div>
        <div class="overhang-info">
            <span class="overhang-label">3':</span>
            <span class="overhang-value">${escapeHtml(part.overhang_3prime)}</span>
        </div>
    `;

    info.appendChild(name);
    if (identifier.textContent) info.appendChild(identifier);
    info.appendChild(type);

    // Show .gb feature labels if available
    if (part.features && part.features.length > 0) {
        const featuresDiv = document.createElement('div');
        featuresDiv.className = 'plasmid-features';
        const seen = new Set();
        const skipLabels = new Set(['source', 'ori', 'ORI', 'pMB1', 'pBR322ori-F', 'pBRforEco', 'G to A']);
        const interestingTypes = new Set(['CDS', 'gene', 'promoter', 'terminator', 'misc_feature', 'regulatory', 'sig_peptide', 'transit_peptide']);
        for (const f of part.features) {
            if (!f.label || !interestingTypes.has(f.type)) continue;
            if (skipLabels.has(f.label)) continue;
            if (f.label.includes('4bp overhang')) continue;
            if (f.label === 'SmR' || f.label === 'AmpR') continue;
            if (seen.has(f.label)) continue;
            seen.add(f.label);
            const span = document.createElement('span');
            span.className = 'feature-label';
            span.textContent = f.label;
            featuresDiv.appendChild(span);
        }
        if (featuresDiv.children.length > 0) {
            info.appendChild(featuresDiv);
        }
    }

    info.appendChild(compatibility);

    card.appendChild(visualization);
    card.appendChild(info);

    return card;
}

/**
 * The banner shown on a part whose stored sequence was repaired.
 *
 * A repaired part reads as a perfectly ordinary record afterwards — right
 * sequence, right overhangs, nothing to say it ever held a whole plasmid. But
 * every cassette and construct built from it beforehand was built from the
 * wrong DNA and is NOT corrected by the repair. So the notice goes at the top
 * of the page where it cannot be missed, rather than inside Comments, which is
 * folded away once it runs past a couple of lines — which the repair note,
 * being several paragraphs, always does.
 *
 * The repair writes the notice into `comments` between a marker line and an
 * explicit terminator. Matching those keeps the two in step without a schema
 * change, so an older database with no repaired parts never shows the banner.
 * The terminator is why this does not guess where the notice ends: the notice
 * is several paragraphs, and the first attempt — cut at the first blank line —
 * showed the headline and silently dropped the warning under it.
 */
const REPAIR_MARKER = 'PART REPAIRED';
const REPAIR_END = '(end of repair notice)';

function repairNotice(part) {
    const comments = (part.comments || '').trim();
    const at = comments.indexOf(REPAIR_MARKER);
    if (at === -1) return '';
    const ends = comments.indexOf(REPAIR_END, at);
    const notice = (ends === -1 ? comments.slice(at) : comments.slice(at, ends)).trim();
    const lines = notice.split('\n');
    const headline = lines[0];
    const body = lines.slice(1).join('\n').trim();
    const paragraphs = body
        ? body.split(/\n\s*\n/).map(p => `<p>${escapeHtml(p.trim())}</p>`).join('')
        : '';
    return `
        <div class="part-detail-section repair-notice" role="status">
            <h3>${escapeHtml(headline)}</h3>
            ${paragraphs}
        </div>`;
}

/**
 * The size of the plasmid the part is supplied in, shown as its own row.
 *
 * A part record carries two sizes and showing one bare number made people read
 * whichever they expected: a 141 bp guide module lives in a 1,979 bp vector, so
 * "size" looked wrong by a factor of fourteen either way. `part_size` is the DNA
 * the record describes; `plasmid_size` is what you pipette, and the number a
 * test digest or a reaction calculation has to agree with. The row is omitted
 * when the two are the same, or when nothing records the plasmid.
 */
function plasmidSizeRow(part) {
    const plasmid = part.plasmid_size;
    if (!plasmid || plasmid === part.sequence.length) return '';
    let source;
    if (!part.plasmid_size_recorded) {
        // Never state an approximation as a fact: the library does not know this
        // part's vector, so say so rather than let the number be taken for one.
        source = 'estimated — no source plasmid recorded for this part';
    } else if (part.plasmid_source_name) {
        // The NAME, never the record id. `plasmid_id` holds a readable vector
        // name for an uploaded part and a uuid for one this app assembled, and
        // printing it raw put a uuid on screen beside the size.
        source = `the plasmid you pipette — ${escapeHtml(String(part.plasmid_source_name))}`;
    } else {
        source = 'the plasmid you pipette';
    }
    return `
                <div class="detail-item">
                    <span class="detail-label">Plasmid size:</span>
                    <span class="detail-value">${plasmid} bp
                        <span class="size-note">${source}</span></span>
                </div>`;
}

/**
 * Format part type for display
 */
function formatPartType(type) {
    const typeMap = {
        'Coding': 'Coding',
        'NonCodingPromoter': 'Promoter',
        'NonCodingTerminator': 'Terminator',
        'NonCodingIntron': 'Intron',
        'NonCodingOther': 'Other',
        'ExpressionCassette': 'Expression Cassette'
    };
    return typeMap[type] || type;
}

/**
 * Get a display name for a part.
 * Shows "Description (plasmid_name)" when the description is meaningful,
 * otherwise just the plasmid name. Generic/auto-generated descriptions
 * (e.g. "synthetic circular DNA") are filtered out.
 */
function partHeading(part) {
    const description = (part.description || '').trim();
    const lower = description.toLowerCase();
    if (!description || lower === 'none' || lower === 'n/a' || lower.includes('synthetic')) return part.name;
    // Descriptions written by the designer end with the identifier in brackets; it is shown
    // on its own line, so it is not repeated here.
    return description.replace(/\s*\(\s*[^()]*\)\s*$/, (match) =>
        (match.includes(part.name) ? '' : match)).trim() || part.name;
}

function getPartDisplayName(name, description) {
    if (!description) return name;
    const lower = description.toLowerCase().trim();
    if (lower === '' || lower === 'none' || lower === 'n/a' || lower.includes('synthetic')) {
        return name;
    }
    return `${description} (${name})`;
}

/**
 * Show part details in modal
 */
async function showPartDetails(partId) {
    const modal = document.getElementById('partModal');
    const detailsContainer = document.getElementById('partDetails');
    
    modal.style.display = 'block';
    detailsContainer.innerHTML = '<div class="loading-spinner">Loading...</div>';

    try {
        const part = await apiRequest(`/api/parts/${partId}`);
        renderPartDetails(part);
    } catch (error) {
        detailsContainer.innerHTML = `<div class="error-message">Failed to load part details: ${escapeHtml(error.message)}</div>`;
    }
}

/**
 * Render part details in modal
 */
function renderPartDetails(part) {
    const detailsContainer = document.getElementById('partDetails');
    document.getElementById('modalPartName').textContent = getPartDisplayName(part.name, part.description);
    
    // Add delete button if user is the contributor (not system parts)
    const modalHeader = document.querySelector('.modal-header');
    let deleteBtn = document.getElementById('deletePartBtn');
    
    // Remove existing delete button if present
    if (deleteBtn) {
        deleteBtn.remove();
    }
    
    // Add download button
    let downloadBtn = document.getElementById('downloadPartBtn');
    if (downloadBtn) {
        downloadBtn.remove();
    }
    
    downloadBtn = document.createElement('button');
    downloadBtn.id = 'downloadPartBtn';
    downloadBtn.className = 'btn btn-primary btn-sm';
    downloadBtn.textContent = 'Download GenBank';
    downloadBtn.onclick = (e) => {
        e.stopPropagation();
        downloadPartGenBank(part.id);
    };
    modalActionsBar(modalHeader).appendChild(downloadBtn);

    // The same, as a SnapGene file
    document.getElementById('downloadPartSnapGeneBtn')?.remove();
    const snapGeneBtn = document.createElement('button');
    snapGeneBtn.id = 'downloadPartSnapGeneBtn';
    snapGeneBtn.className = 'btn btn-secondary btn-sm';
    snapGeneBtn.textContent = 'Download SnapGene';
    snapGeneBtn.onclick = (e) => {
        e.stopPropagation();
        downloadPartGenBank(part.id, 'snapgene');
    };
    modalActionsBar(modalHeader).appendChild(snapGeneBtn);

    // Into a day's page of the suite's Lab Notebook: its diagram and details.
    document.getElementById('notebookPartBtn')?.remove();
    window._shownPart = part;
    if (notebookEnabled()) {
        const notebookBtn = document.createElement('button');
        notebookBtn.id = 'notebookPartBtn';
        notebookBtn.className = 'btn btn-secondary btn-sm';
        notebookBtn.innerHTML = '<img class="tt-glyph" src="/static/trellis/glyphs/notebook.svg" alt=""> Add to notebook';
        notebookBtn.title = "Put this part into a day's page of your Lab Notebook";
        notebookBtn.onclick = (e) => {
            e.stopPropagation();
            addShownPartToNotebook();
        };
        modalActionsBar(modalHeader).appendChild(notebookBtn);
    }
    
    // Add edit button for user-uploaded parts (not system parts) or if user is admin
    const isAdmin = document.body.dataset.isAdmin === 'true';
    const currentUsername = document.body.dataset.username;
    if (isAdmin || (part.contributor && part.contributor !== 'system')) {
        let editBtn = document.getElementById('editPartBtn');
        if (editBtn) {
            editBtn.remove();
        }
        
        editBtn = document.createElement('button');
        editBtn.id = 'editPartBtn';
        editBtn.className = 'btn btn-secondary btn-sm';
        editBtn.textContent = 'Edit Metadata';
        editBtn.onclick = (e) => {
            e.stopPropagation();
            showEditPartModal(part);
        };
        modalActionsBar(modalHeader).appendChild(editBtn);
    }
    
    // Add delete button for user-uploaded parts (not system parts)
    if (part.contributor && part.contributor !== 'system') {
        deleteBtn = document.createElement('button');
        deleteBtn.id = 'deletePartBtn';
        deleteBtn.className = 'btn btn-quiet-danger btn-sm';
        deleteBtn.textContent = 'Delete Part';
        deleteBtn.onclick = (e) => {
            e.stopPropagation();
            deletePart(part.id, part.name);
        };
        modalActionsBar(modalHeader).appendChild(deleteBtn);
    }

    const hasFeatures = part.features && part.features.length > 0;
    
    // GenBank writes a feature's type however the file's author did — CDS, Promoter,
    // Misc._feature, 5'_UTR — so the badge's class is normalised to find its colour.
    const featureTypeClass = (type) =>
        String(type || '').trim().toLowerCase().replace(/['.]/g, '').replace(/[^a-z0-9_-]+/g, '_');

    const html = `
        ${repairNotice(part)}
        <div class="part-detail-section">
            <div class="detail-visualization" id="partVisualization">
            </div>
        </div>

        ${hasFeatures ? `
        <div class="part-detail-section">
            <details class="feature-fold"${part.features.filter(f => f.label && f.type !== 'source').length <= 8 ? ' open' : ''}>
                <summary><h3>GenBank Features <span class="fold-count">${part.features.filter(f => f.label && f.type !== 'source').length}</span></h3></summary>
            <div class="feature-parts-list">
                ${part.features
                    .filter(f => f.label && f.type !== 'source')
                    .map((f, idx) => {
                        const strand = f.strand === -1 ? ' (reverse)' : '';
                        return `
                            <div class="feature-part-item">
                                <div class="feature-part-order">${idx + 1}</div>
                                <div class="feature-part-info">
                                    <div class="feature-part-name">${f.label || 'Unknown'}${strand}</div>
                                    <div class="feature-part-meta">
                                        <span class="type-badge type-${featureTypeClass(f.type)}">${f.type}</span>
                                        <span>${f.start}-${f.end} bp</span>
                                    </div>
                                </div>
                            </div>`;
                    }).join('')}
            </div>
            </details>
        </div>
        ` : ''}

        <div class="part-detail-section">
            <h3>Basic Information</h3>
            <div class="detail-grid">
                <div class="detail-item">
                    <span class="detail-label">Part ID:</span>
                    <span class="detail-value">${escapeHtml(part.id)}</span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Name:</span>
                    <span class="detail-value">${escapeHtml(part.name)}</span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Type:</span>
                    <span class="detail-value"><span class="type-badge type-${part.part_type.toLowerCase()}">${formatPartType(part.part_type)}</span></span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Part size:</span>
                    <span class="detail-value">${part.sequence.length} bp
                        <span class="size-note">the fragment its enzyme releases</span></span>
                </div>
                ${plasmidSizeRow(part)}
            </div>
        </div>

        <div class="part-detail-section">
            <h3>Compatibility Information</h3>
            <div class="detail-grid">
                <div class="detail-item">
                    <span class="detail-label">5' Overhang:</span>
                    <span class="detail-value overhang-value">${escapeHtml(part.overhang_5prime)}</span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">3' Overhang:</span>
                    <span class="detail-value overhang-value">${escapeHtml(part.overhang_3prime)}</span>
                </div>
            </div>
        </div>

        <div class="part-detail-section">
            <h3>Metadata</h3>
            <div class="detail-grid">
                ${part.plasmid_id ? `
                <div class="detail-item">
                    <span class="detail-label">Source Plasmid:</span>
                    <span class="detail-value"><a href="/plasmids?view=${part.plasmid_id}" style="color: var(--primary-color); text-decoration: underline; cursor: pointer;">View Plasmid →</a></span>
                </div>
                ` : ''}
                ${part.level ? `
                <div class="detail-item">
                    <span class="detail-label">Level:</span>
                    <span class="detail-value">${escapeHtml(part.level)}</span>
                </div>
                ` : ''}
                ${part.unit ? `
                <div class="detail-item">
                    <span class="detail-label">Unit:</span>
                    <span class="detail-value">${escapeHtml(part.unit)}</span>
                </div>
                ` : ''}
                ${part.antibiotic ? `
                <div class="detail-item">
                    <span class="detail-label">Antibiotic:</span>
                    <span class="detail-value">${escapeHtml(part.antibiotic)}</span>
                </div>
                ` : ''}
                <div class="detail-item">
                    <span class="detail-label">Lab Source:</span>
                    <span class="detail-value">${escapeHtml(part.lab_source || 'N/A')}</span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Contributor:</span>
                    <span class="detail-value">${escapeHtml(part.contributor || 'N/A')}</span>
                </div>
                ${part.donor_organism ? `
                <div class="detail-item">
                    <span class="detail-label">Donor Organism:</span>
                    <span class="detail-value">${escapeHtml(part.donor_organism)}</span>
                </div>
                ` : ''}
                ${part.host_strain ? `
                <div class="detail-item">
                    <span class="detail-label">Host Strain:</span>
                    <span class="detail-value">${escapeHtml(part.host_strain)}</span>
                </div>
                ` : ''}
                ${part.location_80 ? `
                <div class="detail-item">
                    <span class="detail-label">Location (80-box):</span>
                    <span class="detail-value">${escapeHtml(part.location_80)}</span>
                </div>
                ` : ''}
                ${part.location_96_plate ? `
                <div class="detail-item">
                    <span class="detail-label">Location (96-plate):</span>
                    <span class="detail-value">${escapeHtml(part.location_96_plate)}</span>
                </div>
                ` : ''}
                ${part.reference ? `
                <div class="detail-item">
                    <span class="detail-label">Reference:</span>
                    <span class="detail-value">${escapeHtml(part.reference)}</span>
                </div>
                ` : ''}
                ${part.sequenced ? `
                <div class="detail-item">
                    <span class="detail-label">Sequenced:</span>
                    <span class="detail-value">${escapeHtml(part.sequenced)}</span>
                </div>
                ` : ''}
                <div class="detail-item">
                    <span class="detail-label">Upload Date:</span>
                    <span class="detail-value">${formatDate(part.upload_date)}</span>
                </div>
            </div>
            ${longTextBlock('Description', part.description)}
            ${longTextBlock('Comments', part.comments)}
        </div>

        <div class="part-detail-section">
            <h3>DNA Sequence</h3>
            <div class="sequence-container">
                <pre class="sequence-display">${formatSequence(part.sequence)}</pre>
            </div>
        </div>

        ${['Coding', 'ExpressionCassette'].includes(part.part_type) ? `
        <div class="part-detail-section">
            <h3>Translation</h3>
            <div id="partTranslation">Analysing coding sequence...</div>
        </div>
        ` : ''}

        <div class="part-detail-section">
            <h3>Compatible Parts</h3>
            <div id="compatibleParts">Loading compatible parts...</div>
        </div>
    `;

    detailsContainer.innerHTML = html;

    // Animate the SVG visualization
    const vizContainer = document.getElementById('partVisualization');
    if (vizContainer) {
        const svgUrl = hasFeatures 
            ? `/api/visualize/part/${escapeHtml(part.id)}/features`
            : `/api/visualize/part/${escapeHtml(part.id)}`;
        const animType = hasFeatures ? 'features' : 'part';
        loadAndAnimateSVG(svgUrl, vizContainer, { type: animType });
    }

    // Load compatible parts
    loadCompatibleParts(part.id);

    // Load translation for coding parts
    if (['Coding', 'ExpressionCassette'].includes(part.part_type)) {
        loadPartTranslation(part.id);
    }
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text == null ? '' : String(text);
    return div.innerHTML;
}

/**
 * Load and display coding-sequence / intron-splicing analysis for a part.
 */
async function loadPartTranslation(partId) {
    const container = document.getElementById('partTranslation');
    if (!container) return;

    try {
        const response = await apiRequest(`/api/parts/${partId}/translation`);
        const t = response.translation || {};

        if (!t.has_coding) {
            container.innerHTML =
                '<p class="warning-message">No coding sequence (ATG start) detected in this part.</p>';
            return;
        }

        const nIntrons = (t.intron_positions || []).length;
        const spliced = t.protein_sequence_spliced || '';
        const splicedClean = spliced && !spliced.slice(0, -1).includes('*');
        // Warnings that describe the unspliced genomic frame are expected noise
        // once splicing produces a clean protein; keep them out of the headline.
        const genomicNoise = /genomic sequence|not in frame|premature stop/i;
        const realWarnings = (t.warnings || []).filter(
            w => !(t.requires_splicing && splicedClean && genomicNoise.test(w))
        );

        let html = '';

        if (t.requires_splicing && splicedClean) {
            const introLen = (t.spliced_dna_sequence || '').length;
            html += `<p class="text-muted">${nIntrons} intron(s) removed; spliced protein is ` +
                `${spliced.length} aa from a ${introLen} bp mRNA.</p>`;
        } else if (t.has_introns && nIntrons > 0) {
            html += `<p class="warning-message">Contains ${nIntrons} intron(s); the protein below ` +
                `is from genomic DNA and needs splicing.</p>`;
        }
        realWarnings.forEach(w => {
            html += `<p class="warning-message">${escapeHtml(w)}</p>`;
        });

        if (spliced) {
            html += `
                <div class="translation-item">
                    <div class="detail-label">Spliced protein — ${spliced.length} aa:</div>
                    <pre class="sequence-display protein-sequence">${formatSequence(spliced)}</pre>
                </div>`;
        }
        if (t.spliced_dna_sequence) {
            html += `
                <div class="translation-item">
                    <div class="detail-label">Spliced mRNA — ${t.spliced_dna_sequence.length} bp:</div>
                    <pre class="sequence-display">${formatSequence(t.spliced_dna_sequence)}</pre>
                </div>`;
        }
        if (t.protein_sequence && t.protein_sequence !== spliced) {
            const label = t.requires_splicing ? 'Genomic protein (pre-splicing)' : 'Protein';
            html += `
                <div class="translation-item">
                    <div class="detail-label">${label} — ${t.protein_sequence.length} aa:</div>
                    <pre class="sequence-display">${formatSequence(t.protein_sequence)}</pre>
                </div>`;
        }

        container.innerHTML = html || '<p class="text-muted">Coding region found.</p>';
    } catch (error) {
        container.innerHTML =
            `<p class="error-message">Failed to analyse translation: ${escapeHtml(error.message)}</p>`;
    }
}

/**
 * Load and display compatible parts
 */
async function loadCompatibleParts(partId) {
    const container = document.getElementById('compatibleParts');
    
    try {
        const response = await apiRequest(`/api/parts/${partId}/compatible`);
        const { before, after } = response.compatible;

        if (before.length === 0 && after.length === 0) {
            container.innerHTML = '<p class="text-muted">No compatible parts found.</p>';
            return;
        }

        // The part to open travels as data, read by the delegated listener below, rather than
        // being written into an onclick="" as a JavaScript string literal.
        const row = (part) => {
            const displayName = getPartDisplayName(part.name, part.description);
            const type = String(part.part_type || '');
            return `<div class="compatible-part-item" data-part-id="${escapeHtml(part.id)}">
                    <span class="part-name">${escapeHtml(displayName)}</span>
                    <span class="type-badge type-${escapeHtml(type.toLowerCase())}">${escapeHtml(formatPartType(part.part_type))}</span>
                </div>`;
        };

        let html = '';

        if (before.length > 0) {
            html += '<h4>Can be placed before this part:</h4>';
            html += '<div class="compatible-parts-list">';
            html += before.map(row).join('');
            html += '</div>';
        }

        if (after.length > 0) {
            html += '<h4>Can be placed after this part:</h4>';
            html += '<div class="compatible-parts-list">';
            html += after.map(row).join('');
            html += '</div>';
        }

        container.innerHTML = html;

        if (!container.dataset.actionsWired) {
            container.dataset.actionsWired = '1';
            container.addEventListener('click', (event) => {
                const item = event.target.closest('.compatible-part-item');
                if (item && container.contains(item) && item.dataset.partId) {
                    showPartDetails(item.dataset.partId);
                }
            });
        }
    } catch (error) {
        container.innerHTML = `<p class="error-message">Failed to load compatible parts: ${escapeHtml(error.message)}</p>`;
    }
}

/**
 * Format DNA sequence with line breaks
 */
function formatSequence(sequence) {
    const charsPerLine = 60;
    let formatted = '';
    for (let i = 0; i < sequence.length; i += charsPerLine) {
        formatted += sequence.substring(i, i + charsPerLine) + '\n';
    }
    return formatted.trim();
}

/**
 * Format date for display
 */
function formatDate(dateString) {
    if (!dateString) return 'N/A';
    return euDate(dateString);
}

/**
 * Close the modal
 */
function closeModal() {
    document.getElementById('partModal').style.display = 'none';
}

/**
 * Show loading state
 */
function showLoading() {
    document.getElementById('loadingState').style.display = 'flex';
    document.getElementById('partsContainer').style.display = 'none';
    document.getElementById('emptyState').style.display = 'none';
}

/**
 * Hide loading state
 */
function hideLoading() {
    document.getElementById('loadingState').style.display = 'none';
}

/**
 * Show error state
 */
function showError(message) {
    hideLoading();
    const errorState = document.getElementById('errorState');
    errorState.querySelector('.error-message').textContent = message;
    errorState.style.display = 'block';
    document.getElementById('partsContainer').style.display = 'none';
    document.getElementById('emptyState').style.display = 'none';
}

/**
 * Hide error state
 */
function hideError() {
    document.getElementById('errorState').style.display = 'none';
}

/**
 * Delete a part
 */
async function deletePart(partId, partName) {
    // Confirm deletion
    if (!confirm(`Are you sure you want to delete "${partName}"?\n\nThis action cannot be undone.`)) {
        return;
    }
    
    try {
        await apiRequest(`/api/parts/${partId}`, {
            method: 'DELETE'
        });
        
        // Close modal
        closeModal();
        
        // Show success message
        alert('Part deleted successfully');
        
        // Reload parts list
        await loadParts();
        
    } catch (error) {
        alert(`Failed to delete part: ${error.message}`);
    }
}

/**
 * Download part as a GenBank file, or a SnapGene (.dna) file with format 'snapgene'
 */
function downloadPartGenBank(partId, format = 'genbank') {
    // Create a temporary link and trigger download
    const link = document.createElement('a');
    link.href = `/api/parts/${partId}/download/${format}`;
    link.download = '';  // Filename will be set by server
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
}

/**
 * Show edit part modal
 */
function showEditPartModal(part) {
    const modal = document.getElementById('editPartModal');
    
    // Populate form fields
    document.getElementById('editPartType').value = part.part_type || 'Coding';
    document.getElementById('editDescription').value = part.description || '';
    document.getElementById('editPlasmidId').value = part.plasmid_id || '';
    document.getElementById('editLevel').value = part.level || '';
    document.getElementById('editUnit').value = part.unit || '';
    document.getElementById('editAntibiotic').value = part.antibiotic || '';
    document.getElementById('editOriEcoli').value = part.ori_ecoli || '';
    document.getElementById('editOriAgro').value = part.ori_agro || '';
    document.getElementById('editDonorOrganism').value = part.donor_organism || '';
    document.getElementById('editHostStrain').value = part.host_strain || '';
    document.getElementById('editLocation80').value = part.location_80 || '';
    document.getElementById('editLocation96').value = part.location_96_plate || '';
    document.getElementById('editReference').value = part.reference || '';
    document.getElementById('editPrimerForSeq').value = part.primer_for_seq || '';
    document.getElementById('editSequenced').value = part.sequenced || '';
    document.getElementById('editComments').value = part.comments || '';
    
    // Store part ID for submission
    modal.dataset.partId = part.id;
    
    // Show modal
    modal.style.display = 'block';
}

/**
 * Close edit part modal
 */
function closeEditPartModal() {
    const modal = document.getElementById('editPartModal');
    modal.style.display = 'none';
}

/**
 * Handle edit part form submission
 */
document.addEventListener('DOMContentLoaded', function() {
    const editForm = document.getElementById('editPartForm');
    if (editForm) {
        editForm.addEventListener('submit', async function(e) {
            e.preventDefault();
            
            const modal = document.getElementById('editPartModal');
            const partId = modal.dataset.partId;
            
            if (!partId) {
                alert('Error: Part ID not found');
                return;
            }
            
            // Collect form data
            const data = {
                part_type: document.getElementById('editPartType').value || null,
                description: document.getElementById('editDescription').value || null,
                plasmid_id: document.getElementById('editPlasmidId').value || null,
                level: document.getElementById('editLevel').value || null,
                unit: document.getElementById('editUnit').value || null,
                antibiotic: document.getElementById('editAntibiotic').value || null,
                ori_ecoli: document.getElementById('editOriEcoli').value || null,
                ori_agro: document.getElementById('editOriAgro').value || null,
                donor_organism: document.getElementById('editDonorOrganism').value || null,
                host_strain: document.getElementById('editHostStrain').value || null,
                location_80: document.getElementById('editLocation80').value || null,
                location_96_plate: document.getElementById('editLocation96').value || null,
                reference: document.getElementById('editReference').value || null,
                primer_for_seq: document.getElementById('editPrimerForSeq').value || null,
                sequenced: document.getElementById('editSequenced').value || null,
                comments: document.getElementById('editComments').value || null
            };
            
            try {
                const response = await apiRequest(`/api/parts/${partId}`, {
                    method: 'PUT',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify(data)
                });
                
                // Close edit modal
                closeEditPartModal();

                // Show success message, noting any downstream recompute
                let msg = 'Part metadata updated successfully';
                if (response && Array.isArray(response.recomputed_cassettes)) {
                    const n = response.recomputed_cassettes.length;
                    msg += n
                        ? `\n\nPart type changed: refreshed translation for ${n} cassette(s):\n- ` +
                          response.recomputed_cassettes.join('\n- ')
                        : '\n\nPart type changed: no cassettes use this part.';
                    if (response.coding_warning) {
                        msg += `\n\nNote: ${response.coding_warning}.`;
                    }
                }
                alert(msg);
                
                // Reload the parts list so the card grid reflects the change
                // (e.g. updated description in the card title)
                await loadParts();
                
                // Reload part details
                await showPartDetails(partId);
                
            } catch (error) {
                alert(`Failed to update part: ${error.message}`);
            }
        });
    }
});

// Export for use in other modules
window.initPartsBrowser = initPartsBrowser;
window.showPartDetails = showPartDetails;
window.closeEditPartModal = closeEditPartModal;
