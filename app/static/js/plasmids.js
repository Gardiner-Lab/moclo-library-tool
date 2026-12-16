/**
 * Plasmids JavaScript
 * Handles plasmid listing, viewing, and export
 */

let allPlasmids = [];
let filteredPlasmids = [];
let searchQuery = '';

/**
 * Initialize the plasmids page
 */
async function initPlasmids() {
    // Set up event listeners
    document.getElementById('searchInput').addEventListener('input', handleSearch);
    // Load plasmids, and again when the tab comes back into view
    await loadPlasmids();
    reloadWhenShown(() => loadPlasmids({ quiet: true }));
    
    // Auto-open plasmid detail if ?view=<id> is in the URL
    const urlParams = new URLSearchParams(window.location.search);
    const viewId = urlParams.get('view');
    if (viewId) {
        viewPlasmid(viewId);
    }
}

/**
 * Load all plasmids. Quiet (a reload behind the page, after an edit or on coming back to the tab):
 * no spinner, and a failure leaves the list as it was. The search typed is kept either way.
 */
async function loadPlasmids({ quiet = false } = {}) {
    const container = document.getElementById('plasmidsContainer');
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
        const response = await apiRequest('/api/plasmids');
        allPlasmids = response.plasmids || [];
        
        // Hide loading
        loadingState.style.display = 'none';
        errorState.style.display = 'none';
        
        if (allPlasmids.length === 0) {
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
        errorState.querySelector('.error-message').textContent = `Failed to load plasmids: ${error.message}`;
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
 * Apply search filter
 */
function applyFilter() {
    if (!searchQuery) {
        filteredPlasmids = [...allPlasmids];
    } else {
        filteredPlasmids = allPlasmids.filter(plasmid => {
            const featureText = getPlasmidFeatureLabels(plasmid).join(' ').toLowerCase();
            return plasmid.name.toLowerCase().includes(searchQuery) ||
                   plasmid.id.toLowerCase().includes(searchQuery) ||
                   featureText.includes(searchQuery);
        });
    }
    renderPlasmids();
}

/**
 * Render plasmids list
 */
/**
 * Wire the card buttons once, on the container. The cards are replaced on every search and
 * refresh, so the listener lives on the container that survives them.
 */
function wirePlasmidCardActions(container) {
    if (container.dataset.actionsWired) return;
    container.dataset.actionsWired = '1';
    container.addEventListener('click', (event) => {
        const button = event.target.closest('[data-action]');
        if (!button || !container.contains(button)) return;
        const card = button.closest('.plasmid-card');
        if (!card) return;
        const id = card.dataset.plasmidId;
        switch (button.dataset.action) {
            case 'view':
                viewPlasmid(id);
                break;
            case 'delete':
                deletePlasmid(id, card.dataset.plasmidName || '');
                break;
            case 'export':
                exportPlasmid(id, button.dataset.format);
                break;
        }
    });
}

function renderPlasmids() {
    const container = document.getElementById('plasmidsContainer');
    const emptyState = document.getElementById('emptyState');

    wirePlasmidCardActions(container);
    container.innerHTML = '';

    if (filteredPlasmids.length === 0) {
        container.style.display = 'none';
        emptyState.style.display = 'block';
        if (allPlasmids.length > 0) {
            emptyState.querySelector('p').textContent = 'No plasmids match your search.';
        }
        return;
    }
    
    container.style.display = 'grid';
    emptyState.style.display = 'none';
    
    filteredPlasmids.forEach(plasmid => {
        const card = createPlasmidCard(plasmid);
        container.appendChild(card);
    });
}

/**
 * Get feature labels from the plasmid's .gb features.
 * Extracts meaningful feature labels (CDS, promoter, gene, etc.)
 * that were annotated in the original GenBank files.
 * Returns array of "label (type)" strings.
 */
function getPlasmidFeatureLabels(plasmid) {
    if (!plasmid.features || plasmid.features.length === 0) {
        return [];
    }

    // Feature types we want to highlight on the card
    const interestingTypes = new Set([
        'CDS', 'gene', 'promoter', 'terminator', 'misc_feature',
        'regulatory', 'sig_peptide', 'transit_peptide'
    ]);

    // Labels to skip (generic/uninformative)
    const skipLabels = new Set([
        'source', 'ori', 'ORI', 'pMB1', 'pBR322ori-F', 'pBRforEco',
        'G to A'
    ]);

    const labels = [];
    const seen = new Set();

    for (const feature of plasmid.features) {
        if (!feature.label) continue;
        if (!interestingTypes.has(feature.type)) continue;
        if (skipLabels.has(feature.label)) continue;

        // Skip overhang markers
        if (feature.label.includes('4bp overhang')) continue;
        // Skip backbone resistance markers (SmR, AmpR) unless user's insert
        if (feature.label === 'SmR' || feature.label === 'AmpR') continue;

        const key = feature.label;
        if (seen.has(key)) continue;
        seen.add(key);

        labels.push(feature.label);
    }
    return labels;
}

/**
 * Create a plasmid card element
 */
function createPlasmidCard(plasmid) {
    const card = document.createElement('div');
    card.className = 'plasmid-card';
    
    const cassettesText = plasmid.cassette_count === 1 ? '1 cassette' : `${plasmid.cassette_count} cassettes`;
    const featureLabels = getPlasmidFeatureLabels(plasmid);
    
    // A card is a glance, not the full annotation. One construct here carries 29 interesting
    // features, and listing them all made that card half again as tall as its neighbours and
    // buried the buttons under a wall of pills. The whole list is in the detail view, where it
    // is folded, so the card shows the first few and says how many more there are.
    const FEATURES_ON_CARD = 8;
    let featuresHtml = '';
    if (featureLabels.length > 0) {
        const shown = featureLabels.slice(0, FEATURES_ON_CARD);
        const hidden = featureLabels.length - shown.length;
        featuresHtml = `
            <div class="plasmid-features">
                ${shown.map(label => `<span class="feature-label">${escapeHtml(label)}</span>`).join('')}
                ${hidden > 0
                    ? `<span class="feature-label feature-label-more"
                             title="${escapeHtml(featureLabels.length)} features in all; open the plasmid to see them">`
                      + `+${escapeHtml(hidden)} more</span>`
                    : ''}
            </div>
        `;
    }
    
    card.innerHTML = `
        <div class="plasmid-card-header">
            <h3>${escapeHtml(plasmid.name)}</h3>
            <div class="plasmid-card-badges">
                <span class="badge badge-success">${cassettesText}</span>
                <span class="badge badge-secondary">${escapeHtml(plasmid.size)} bp</span>
            </div>
        </div>
        <div class="plasmid-card-body">
            ${featuresHtml}
            <div class="plasmid-meta">
                <div class="meta-item">
                    <span class="meta-label">Created</span>
                    <span class="meta-value">${escapeHtml(formatDate(plasmid.created_at))}</span>
                </div>
                ${plasmid.metadata && plasmid.metadata.assembly_method ? `
                <div class="meta-item">
                    <span class="meta-label">Method</span>
                    <span class="meta-value">${escapeHtml(plasmid.metadata.assembly_method)}</span>
                </div>
                ` : ''}
            </div>
        </div>
        <div class="plasmid-card-actions">
            <div class="card-actions-main">
                <button class="btn btn-sm btn-primary" data-action="view">
                    View Details
                </button>
                <button class="btn btn-sm btn-quiet-danger" data-action="delete">
                    Delete
                </button>
            </div>
            <div class="card-downloads">
                <span class="downloads-label">Download</span>
                <button class="btn-download" data-action="export" data-format="genbank" title="Download as GenBank">GenBank</button>
                <button class="btn-download" data-action="export" data-format="snapgene" title="Download as SnapGene (.dna)">SnapGene</button>
                <button class="btn-download" data-action="export" data-format="fasta" title="Download as FASTA">FASTA</button>
                <button class="btn-download" data-action="export" data-format="image" title="Download the map as a PNG image">Image</button>
            </div>
        </div>
    `;

    // Carried as data and read by the delegated listener on the container, rather than pasted
    // into an onclick="" as a JavaScript string literal: escapeHtml turns an apostrophe into
    // &#39;, which the attribute decodes back to ' before the script is parsed, so a plasmid
    // called "Mary's construct" broke its own buttons and a crafted name ran as script.
    card.dataset.plasmidId = plasmid.id;
    card.dataset.plasmidName = plasmid.name == null ? '' : plasmid.name;

    return card;
}

/**
 * View plasmid details
 */
async function viewPlasmid(plasmidId) {
    try {
        const response = await apiRequest(`/api/plasmids/${plasmidId}`);
        showPlasmidModal(response);
    } catch (error) {
        showFlashMessage(`Failed to load plasmid: ${error.message}`, 'error');
    }
}

/**
 * Show plasmid detail modal
 */
function showPlasmidModal(plasmid) {
    const modal = document.getElementById('plasmidDetailModal');
    const nameElement = document.getElementById('modalPlasmidName');
    const detailsElement = document.getElementById('plasmidDetailContent');
    
    nameElement.textContent = plasmid.name;
    // Kept for "Add to notebook", which puts this plasmid into a day's page.
    window._shownPlasmid = plasmid;
    
    // Build details HTML
    let html = `
        <div class="detail-section">
            <h3>Basic Information</h3>
            <div class="detail-grid">
                <div class="detail-item">
                    <span class="detail-label">Size:</span>
                    <span class="detail-value">${escapeHtml(plasmid.size)} bp</span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Cassettes:</span>
                    <span class="detail-value">${plasmid.cassette_count}</span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Created:</span>
                    <span class="detail-value">${formatDate(plasmid.created_at)}</span>
                </div>
            </div>
        </div>
    `;
    
    // Metadata
    if (plasmid.metadata) {
        html += `
            <div class="detail-section">
                <h3>Assembly Information</h3>
                <div class="detail-grid">
        `;
        
        if (plasmid.metadata.backbone_name) {
            html += `
                <div class="detail-item">
                    <span class="detail-label">Backbone:</span>
                    <span class="detail-value">${escapeHtml(plasmid.metadata.backbone_name)}</span>
                </div>
            `;
        }
        
        if (plasmid.metadata.assembly_method) {
            html += `
                <div class="detail-item">
                    <span class="detail-label">Method:</span>
                    <span class="detail-value">${escapeHtml(plasmid.metadata.assembly_method)}</span>
                </div>
            `;
        }

        const strat = plasmid.metadata.moclo_strategy;
        if (strat && strat.enzyme) {
            html += `
                <div class="detail-item">
                    <span class="detail-label">Enzyme:</span>
                    <span class="detail-value">${escapeHtml(strat.enzyme)}${strat.level_label ? ' · ' + escapeHtml(strat.level_label) : ''}</span>
                </div>
            `;
        }

        html += `
                </div>
            </div>
        `;
    }

    // The map, drawn as the Sequence Editor draws it; filled in once loaded.
    html += `
        <div class="detail-section">
            <h3>Map</h3>
            <div class="plasmid-map" id="plasmidMap"><div class="text-muted">Drawing the map...</div></div>
        </div>
    `;

    // MoClo assembly strategy — the full fragment breakdown (promoter + all
    // Level 0 parts) with sizes and overhangs, for ALL plasmids. Rendered from
    // metadata.moclo_strategy (preferred) or built from cassette_details.
    html += renderMocloStrategy(plasmid);

    // Cassettes section with images
    if (plasmid.cassette_ids && plasmid.cassette_ids.length > 0) {
        html += `
            <div class="detail-section">
                <h3>Cassettes (${plasmid.cassette_ids.length})</h3>
                <div class="cassettes-with-images">
        `;
        
        plasmid.cassette_ids.forEach((cassetteId, index) => {
            const cassetteName = plasmid.metadata && plasmid.metadata.cassette_names 
                ? plasmid.metadata.cassette_names[index] 
                : `Cassette ${index + 1}`;
            
            html += `
                <div class="cassette-image-item">
                    <div class="cassette-image-wrapper">
                        <img src="/api/visualize/cassette/${cassetteId}" 
                             alt="${escapeHtml(cassetteName)}"
                             onerror="this.src='data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 width=%22200%22 height=%2260%22%3E%3Crect width=%22200%22 height=%2260%22 fill=%22%23f0f0f0%22/%3E%3Ctext x=%2250%25%22 y=%2250%25%22 text-anchor=%22middle%22 dy=%22.3em%22 fill=%22%23999%22%3ENo Image%3C/text%3E%3C/svg%3E'"
                             class="cassette-image">
                    </div>
                    <div class="cassette-name-full" title="${escapeHtml(cassetteName)}">
                        ${escapeHtml(cassetteName)}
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
    if (plasmid.features && plasmid.features.length > 0) {
        // A plasmid carries dozens of annotations. They are folded away unless there are only a
        // few, so the sections after them are reachable without scrolling past the whole list.
        html += `
            <div class="detail-section">
                <details class="feature-fold"${plasmid.features.length <= 8 ? ' open' : ''}>
                    <summary><h3>Features <span class="fold-count">${plasmid.features.length}</span></h3></summary>
                <div class="features-list">
        `;
        
        // Show all features
        plasmid.features.forEach(feature => {
            html += `
                <div class="feature-item">
                    <span class="feature-type">${feature.type}</span>
                    <span class="feature-label" title="${escapeHtml(feature.label)}">${escapeHtml(feature.label)}</span>
                    <span class="feature-position">${feature.start}-${feature.end}</span>
                </div>
            `;
        });
        
        html += `
                </div>
                </details>
            </div>
        `;
    }
    
    // Translation (per transcription unit) — filled in asynchronously
    html += `
        <div class="detail-section" id="plasmidTranslation">
            <h3>Translation</h3>
            <div>Analysing transcription units...</div>
        </div>
    `;

    // Export options come first, so they are there without scrolling past the map and strategy.
    html = `
        <div class="detail-section">
            <h3>Export Options</h3>
            <div class="export-buttons">
                <span class="export-label">Download</span>
                <button class="btn btn-primary" onclick="exportPlasmid('${plasmid.id}', 'genbank')" title="Download as GenBank">GenBank</button>
                <button class="btn btn-primary" onclick="exportPlasmid('${plasmid.id}', 'snapgene')" title="Download as a SnapGene file">SnapGene</button>
                <button class="btn btn-primary" onclick="exportPlasmid('${plasmid.id}', 'fasta')" title="Download as FASTA">FASTA</button>
                <button class="btn btn-primary" onclick="exportPlasmid('${plasmid.id}', 'image')" title="Download the map as a PNG picture">Map (PNG)</button>
                <a class="btn btn-primary" href="/api/plasmids/${plasmid.id}/map.svg?download=1" download title="Download the map as an SVG picture">Map (SVG)</a>
                ${notebookButtonHtml('addShownPlasmidToNotebook()', 'btn btn-primary export-notebook')}
            </div>
        </div>
    ` + html;

    // Edit metadata — shown to the owner, or a user it is shared with.
    if (plasmid.can_edit) {
        html += `
            <div class="detail-section">
                <h3>Edit Metadata</h3>
                <div id="plasmidEditForm">${renderPlasmidEditForm(plasmid)}</div>
            </div>
        `;
    }

    // Manage access — a lab admin of the owner's lab grants/revokes edit access.
    if (plasmid.can_manage_access) {
        html += `
            <div class="detail-section">
                <h3>Manage Access</h3>
                <div class="text-muted" style="margin-bottom:0.5rem;">
                    The owner always has access. Add users below to let
                    them edit this plasmid's metadata.
                </div>
                <div class="export-buttons" style="margin-bottom:0.5rem;">
                    <input type="text" id="plasmidShareUsername" placeholder="username"
                           style="padding:0.35rem 0.5rem; min-width:180px;">
                    <button class="btn btn-sm btn-primary"
                            onclick="addPlasmidShare('${plasmid.id}')">Add user</button>
                </div>
                <div id="plasmidShareList"></div>
            </div>
        `;
    }

    detailsElement.innerHTML = html;
    modal.style.display = 'block';

    if (plasmid.can_manage_access) {
        loadPlasmidShares(plasmid.id);
    }
    loadPlasmidTranslation(plasmid.id);
    loadPlasmidMap(plasmid.id);
}

/**
 * The plasmid's map, as the Sequence Editor draws it, put in the page (not an
 * <img>) so hovering a feature or site names it.
 */
async function loadPlasmidMap(plasmidId) {
    const box = document.getElementById('plasmidMap');
    if (!box) return;
    try {
        const res = await fetch(`/api/plasmids/${plasmidId}/map.svg`, { credentials: 'same-origin' });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const svg = new DOMParser().parseFromString(await res.text(), 'image/svg+xml').documentElement;
        if (svg.nodeName !== 'svg') throw new Error('not a map');
        if (document.getElementById('plasmidMap') === box) box.replaceChildren(document.importNode(svg, true));
    } catch (error) {
        box.innerHTML = `<div class="text-muted">The map could not be drawn (${escapeHtml(error.message)}).</div>`;
    }
}

// Keep the editable metadata keys in sync with the backend allowlist
// (EDITABLE_PLASMID_METADATA_KEYS in app/api/plasmids.py).
const PLASMID_EDITABLE_FIELDS = [
    ['description', 'Description'],
    ['notes', 'Notes'],
    ['reference', 'Reference'],
    ['antibiotic', 'Antibiotic'],
    ['host_strain', 'Host strain'],
    ['location_80', 'Location (-80)'],
    ['location_96_plate', '96-well plate location'],
    ['sequenced', 'Sequenced'],
    ['comments', 'Comments'],
    ['contributor', 'Contributor'],
    ['donor_organism', 'Donor organism'],
    ['lab_source', 'Lab source'],
];

/**
 * Render the metadata edit form for a plasmid.
 */
function renderPlasmidEditForm(plasmid) {
    const md = plasmid.metadata || {};
    let rows = `
        <div class="detail-item" style="margin-bottom:0.5rem;">
            <label class="detail-label" for="peditName">Name</label>
            <input type="text" id="peditName" value="${escapeHtml(plasmid.name || '')}"
                   style="width:100%; padding:0.35rem 0.5rem;">
        </div>
    `;
    PLASMID_EDITABLE_FIELDS.forEach(([key, label]) => {
        const val = md[key] == null ? '' : String(md[key]);
        rows += `
            <div class="detail-item" style="margin-bottom:0.5rem;">
                <label class="detail-label" for="pedit_${key}">${escapeHtml(label)}</label>
                <input type="text" id="pedit_${key}" value="${escapeHtml(val)}"
                       style="width:100%; padding:0.35rem 0.5rem;">
            </div>
        `;
    });
    rows += `
        <button class="btn btn-sm btn-primary" onclick="savePlasmidMetadata('${plasmid.id}')">
            Save metadata
        </button>
    `;
    return rows;
}

/**
 * Collect the edit form values and PUT them to the plasmid endpoint.
 */
async function savePlasmidMetadata(plasmidId) {
    const nameEl = document.getElementById('peditName');
    const body = { name: nameEl ? nameEl.value.trim() : undefined, metadata: {} };
    PLASMID_EDITABLE_FIELDS.forEach(([key]) => {
        const el = document.getElementById(`pedit_${key}`);
        if (el) body.metadata[key] = el.value;
    });
    try {
        const res = await apiRequest(`/api/plasmids/${plasmidId}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
        });
        showFlashMessage('Plasmid metadata saved', 'success');
        // Re-render the modal with the fresh data.
        if (res && res.plasmid) {
            // get_plasmid adds permission hints; re-fetch to keep them.
            await viewPlasmid(plasmidId);
        }
        // And the card behind it, so a new name shows there too.
        loadPlasmids({ quiet: true });
    } catch (error) {
        showFlashMessage(`Failed to save: ${error.message}`, 'error');
    }
}

/**
 * Load and render the share list for a lab admin (Manage Access).
 */
async function loadPlasmidShares(plasmidId) {
    const container = document.getElementById('plasmidShareList');
    if (!container) return;
    try {
        const data = await apiRequest(`/api/admin/plasmids/${plasmidId}/share`);
        const shared = data.shared_with || [];
        let html = `<div class="text-muted" style="margin-bottom:0.35rem;">Owner: ${escapeHtml(data.owner_username || '')}</div>`;
        if (shared.length === 0) {
            html += '<div class="text-muted">Not shared with anyone yet.</div>';
        } else {
            html += '<ul style="margin:0; padding-left:1rem;">';
            shared.forEach(u => {
                html += `
                    <li style="margin-bottom:0.25rem;">
                        ${escapeHtml(u.username)}${u.exists ? '' : ' (missing)'}
                        <button class="btn btn-sm btn-danger" style="margin-left:0.5rem;"
                                onclick="removePlasmidShare('${plasmidId}', '${u.id}')">Remove</button>
                    </li>
                `;
            });
            html += '</ul>';
        }
        container.innerHTML = html;
    } catch (error) {
        container.innerHTML = `<div class="error-message">Failed to load access list: ${escapeHtml(error.message)}</div>`;
    }
}

/**
 * Lab admin: grant a user edit access to a plasmid.
 */
async function addPlasmidShare(plasmidId) {
    const input = document.getElementById('plasmidShareUsername');
    const username = input ? input.value.trim() : '';
    if (!username) {
        showFlashMessage('Enter a username to add', 'error');
        return;
    }
    try {
        await apiRequest(`/api/admin/plasmids/${plasmidId}/share`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username }),
        });
        if (input) input.value = '';
        showFlashMessage(`Shared with ${username}`, 'success');
        loadPlasmidShares(plasmidId);
    } catch (error) {
        showFlashMessage(`Failed to share: ${error.message}`, 'error');
    }
}

/**
 * Lab admin: revoke a user's edit access to a plasmid.
 */
async function removePlasmidShare(plasmidId, userId) {
    try {
        await apiRequest(`/api/admin/plasmids/${plasmidId}/share/${userId}`, {
            method: 'DELETE',
        });
        showFlashMessage('Access removed', 'success');
        loadPlasmidShares(plasmidId);
    } catch (error) {
        showFlashMessage(`Failed to remove access: ${error.message}`, 'error');
    }
}

/**
 * Fetch and render per-transcription-unit translation for a Level 2+ plasmid.
 */
async function loadPlasmidTranslation(plasmidId) {
    const container = document.getElementById('plasmidTranslation');
    if (!container) return;

    try {
        const data = await apiRequest(`/api/plasmids/${plasmidId}/translation`);
        const units = data.transcription_units || [];

        let html = '<h3>Translation</h3>';
        if (units.length === 0) {
            html += '<div class="text-muted">No transcription units found.</div>';
            container.innerHTML = html;
            return;
        }

        const codingUnits = data.coding_units || [];
        html += `<div class="text-muted">${codingUnits.length} of ${units.length} unit(s) contain a coding sequence.</div>`;

        units.forEach(tu => {
            const t = tu.translation || {};
            const spliced = t.protein_sequence_spliced || '';
            const protein = spliced || t.protein_sequence || '';
            html += `<div class="translation-item">`;
            html += `<div class="detail-label">${escapeHtml(tu.cassette_name || 'unit')} — `;
            html += tu.has_coding
                ? `${(protein || '').replace(/\*$/, '').length} aa${spliced ? ' (spliced)' : ''}`
                : 'no coding sequence';
            html += `</div>`;
            if (tu.coding_parts && tu.coding_parts.length > 0) {
                html += `<div class="text-muted">Coding part(s): ${tu.coding_parts.map(p => escapeHtml(p)).join(', ')}</div>`;
            }
            if (protein) {
                html += `<pre class="sequence-display protein-sequence">${protein.replace(/(.{60})/g, '$1\n')}</pre>`;
            }
            html += `</div>`;
        });

        container.innerHTML = html;
    } catch (error) {
        container.innerHTML =
            `<h3>Translation</h3><div class="error-message">Failed to analyse translation: ${escapeHtml(error.message)}</div>`;
    }
}

/**
 * Build the flat MoClo strategy fragment list for a plasmid. Prefers the
 * stored metadata.moclo_strategy; otherwise reconstructs it from
 * metadata.cassette_details (expanding any captured Level 0 sub_parts) so older
 * plasmids still show a full breakdown.
 *
 * Returns { enzyme, level_label, fragments: [{name,size,role,part_type,
 *           overhang_5prime,overhang_3prime,source_vector,cassette_name}] } or null.
 */
function buildStrategyFragments(plasmid) {
    const meta = plasmid.metadata || {};
    if (meta.moclo_strategy && Array.isArray(meta.moclo_strategy.fragments) && meta.moclo_strategy.fragments.length) {
        return meta.moclo_strategy;
    }

    // Fallback: reconstruct from cassette_details.
    const details = meta.cassette_details;
    if (!Array.isArray(details) || details.length === 0) return null;

    const level = meta.moclo_level;
    const enzyme = level === 2 ? 'BpiI' : 'BsaI';
    const levelLabel = level === 2 ? 'Level 1 → Level 2' : 'Level 0 → Level 1';

    const fragments = [];
    if (meta.backbone_name) {
        fragments.push({
            name: meta.backbone_name, size: meta.backbone_size || 0, role: 'vector',
            part_type: 'Backbone', source_vector: meta.backbone_plasmid_id || null,
        });
    }
    details.forEach(d => {
        (d.parts || []).forEach(p => {
            const rows = (Array.isArray(p.sub_parts) && p.sub_parts.length) ? p.sub_parts : [p];
            rows.forEach(r => {
                fragments.push({
                    name: r.part_name || 'Part',
                    // The whole plasmid. Never sequence_length: that is the
                    // insert the enzyme releases (23 bp for a MoClo dummy),
                    // and this number is pipetted as plasmid.
                    size: r.size || null,
                    size_recorded: r.size_recorded,
                    role: 'insert',
                    part_type: r.part_type || '',
                    level: r.level,
                    overhang_5prime: r.overhang_5prime,
                    overhang_3prime: r.overhang_3prime,
                    source_vector: r.source_vector,
                    cassette_name: d.cassette_name,
                });
            });
        });
    });

    if (fragments.length === 0) return null;
    return { enzyme: enzyme, level_label: levelLabel, moclo_level: level, fragments: fragments };
}

/**
 * Render the "MoClo Assembly Strategy" detail section for a plasmid: a table of
 * every fragment (backbone + each Level 0 part) with type, size and overhangs,
 * plus a button to pre-fill the protocol-page reaction calculator.
 */
function renderMocloStrategy(plasmid) {
    const strat = buildStrategyFragments(plasmid);
    if (!strat) return '';

    const typeLabel = {
        'Backbone': 'Backbone', 'Coding': 'Coding', 'NonCodingPromoter': 'Promoter',
        'NonCodingTerminator': 'Terminator', 'NonCodingIntron': 'Intron',
        'NonCodingOther': 'Other', 'ExpressionCassette': 'Expression cassette',
    };

    let rows = '';
    strat.fragments.forEach(f => {
        const roleTag = f.role === 'vector'
            ? '<span class="strategy-role strategy-role-vector">vector</span>'
            : '<span class="strategy-role strategy-role-insert">insert</span>';
        const oh = (f.overhang_5prime || f.overhang_3prime)
            ? `${escapeHtml(f.overhang_5prime || '—')} / ${escapeHtml(f.overhang_3prime || '—')}`
            : '—';
        // Append the source plasmid id in parentheses after the name when it is
        // a meaningful id (not a UUID record-link) and not already in the name,
        // e.g. "zCas9 unit (pICH47802)".
        const rawPid = f.source_vector || f.plasmid_id;
        const isUuid = rawPid && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(String(rawPid));
        const pid = (rawPid && !isUuid) ? String(rawPid) : null;
        const nameWithPid = (pid && !String(f.name || '').toLowerCase().includes(pid.toLowerCase()))
            ? `${escapeHtml(f.name)} <span class="text-muted">(${escapeHtml(pid)})</span>`
            : escapeHtml(f.name);
        rows += `
            <tr>
                <td>${nameWithPid}</td>
                <td>${roleTag}</td>
                <td>${escapeHtml(typeLabel[f.part_type] || f.part_type || '')}</td>
                <td style="text-align:right;">${f.size
                    ? f.size + ' bp' + (f.size_recorded === false
                        ? ' <span class="text-muted" title="Estimated: the library does not hold this plasmid\'s size">approx.</span>'
                        : '')
                    : '<span class="text-muted" title="No plasmid size for this part — the reaction cannot be worked out from it">size unknown</span>'}</td>
                <td><code>${oh}</code></td>
            </tr>`;
    });

    const insertCount = strat.fragments.filter(f => f.role === 'insert').length;

    // Stash the strategy on the plasmid so the calculator handoff can read it.
    window._plasmidStrategies = window._plasmidStrategies || {};
    window._plasmidStrategies[plasmid.id] = { strat: strat, name: plasmid.name };

    return `
        <div class="detail-section">
            <h3>MoClo Assembly Strategy</h3>
            <p class="text-muted" style="margin-top:-0.25rem;">
                ${escapeHtml(strat.enzyme)} assembly${strat.level_label ? ' · ' + escapeHtml(strat.level_label) : ''}
                — 1 acceptor vector + ${insertCount} insert fragment(s). Each part is supplied as its own plasmid,
                and the size shown is that whole plasmid — what you pipette, and what the reaction calculator
                needs. A size marked <em>approx.</em> is an estimate, not a size the library holds.
            </p>
            <table class="strategy-table">
                <thead>
                    <tr><th>Fragment</th><th>Role</th><th>Type</th><th style="text-align:right;">Size</th><th>Overhangs (5'/3')</th></tr>
                </thead>
                <tbody>${rows}</tbody>
            </table>
            <div style="margin-top:0.75rem; display:flex; gap:0.5rem; flex-wrap:wrap; align-items:center;">
                <button class="btn btn-primary"
                        onclick="sendStrategyToCalculator('${plasmid.id}')">
                    Send to reaction calculator ${glyph('arrow-right')}
                </button>
                <button class="btn btn-success"
                        onclick="savePlasmidToDashboard('${plasmid.id}')">
                    ${glyph('star')} Save to dashboard
                </button>
            </div>
        </div>
    `;
}

/**
 * Save a plasmid (its MoClo strategy summary) to the user's dashboard so it can
 * be revisited and re-opened in the reaction calculator later.
 */
async function savePlasmidToDashboard(plasmidId) {
    const entry = (window._plasmidStrategies || {})[plasmidId];
    if (!entry) return;
    const strat = entry.strat;
    const payload = {
        item_type: 'plasmid',
        ref_id: plasmidId,
        title: entry.name || 'Plasmid',
        summary: {
            kind: 'plasmid',
            reactions: [{
                label: strat.level_label || ('Level ' + (strat.moclo_level || '')),
                level: strat.moclo_level === 1 ? '1' : '2',
                enzyme: strat.enzyme,
                fragments: strat.fragments.map(f => ({
                    // Saved as null when unknown, not 0: a saved reaction is
                    // re-opened in the calculator months later, and 0 bp there
                    // is a silent zero dose rather than a question.
                    name: f.name, size: f.size || null,
                    size_recorded: f.size_recorded,
                    role: f.role === 'vector' ? 'vector' : 'insert',
                })),
            }],
            records: { plasmid_id: plasmidId },
        },
    };
    try {
        await apiRequest('/api/me/saved', { method: 'POST', body: JSON.stringify(payload) });
        showFlashMessage('Saved "' + (entry.name || 'plasmid') + '" to your dashboard.', 'success');
    } catch (e) {
        showFlashMessage(e.message || 'Failed to save to dashboard', 'error');
    }
}

/**
 * Hand the plasmid's MoClo strategy to the protocol-page reaction calculator.
 * Stores a fragment list in sessionStorage and navigates to /protocol, which
 * reads it and pre-fills the DNA fragment rows + reaction level.
 */
function sendStrategyToCalculator(plasmidId) {
    const entry = (window._plasmidStrategies || {})[plasmidId];
    if (!entry) return;
    const strat = entry.strat;

    const payload = {
        source: 'plasmid',
        plasmid_name: entry.name,
        level: strat.moclo_level === 1 ? '1' : '2',
        enzyme: strat.enzyme,
        fragments: strat.fragments.map(f => ({
            name: f.name,
            // null, not 0, when it is not known: the calculator names a
            // fragment it cannot size instead of dosing it at zero.
            size: f.size || null,
            size_recorded: f.size_recorded,
            role: f.role === 'vector' ? 'vector' : 'insert',
        })),
    };
    try {
        sessionStorage.setItem('mocloCalculatorPrefill', JSON.stringify(payload));
    } catch (e) {
        // sessionStorage may be unavailable; fall back to a query flag.
    }
    window.location.href = '/protocol#calculator';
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
 * Close plasmid modal
 */
function closePlasmidModal() {
    const modal = document.getElementById('plasmidDetailModal');
    modal.style.display = 'none';
}

// Alias for template
window.closePlasmidDetail = closePlasmidModal;

/**
 * Export plasmid
 */
async function exportPlasmid(plasmidId, format) {
    try {
        const formatMap = {
            'genbank': 'genbank',
            'snapgene': 'snapgene',
            'fasta': 'fasta',
            'image': 'image'
        };
        
        const endpoint = `/api/plasmids/${plasmidId}/export/${formatMap[format]}`;
        
        // Create a temporary link and click it to download
        const link = document.createElement('a');
        link.href = endpoint;
        link.download = '';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        
        showFlashMessage(`Exporting plasmid as ${format}...`, 'success');
        
    } catch (error) {
        showFlashMessage(`Failed to export plasmid: ${error.message}`, 'error');
    }
}

/**
 * Delete plasmid
 */
async function deletePlasmid(plasmidId, plasmidName) {
    // Parts cut from this plasmid name it by id, so deleting it leaves them pointing at
    // nothing. Say which parts those are before anything is deleted. Their size is copied
    // onto them as it goes, so the reaction calculator keeps working.
    let warning = '';
    try {
        const { parts = [] } = await apiRequest(`/api/plasmids/${plasmidId}/dependents`);
        if (parts.length) {
            const named = parts.slice(0, 5).map(p => `  • ${p.name}`).join('\n');
            const rest = parts.length > 5 ? `\n  …and ${parts.length - 5} more` : '';
            const many = parts.length > 1;
            warning = `\n\n${parts.length} part${many ? 's were' : ' was'} cut from this plasmid:\n`
                + `${named}${rest}\n\n`
                + `${many ? 'They will stay' : 'It will stay'} in the parts library, but will no longer `
                + `link to a plasmid. ${many ? 'Their sizes are' : 'Its size is'} kept, `
                + `so reaction calculations stay right.`;
        }
    } catch (error) {
        // Asking failed: still allow the delete, but do not claim there is nothing depending on it.
        warning = '\n\nCould not check which parts were cut from this plasmid.';
    }

    if (!confirm(`Are you sure you want to delete "${plasmidName}"? This action cannot be undone.${warning}`)) {
        return;
    }

    try {
        await apiRequest(`/api/plasmids/${plasmidId}`, {
            method: 'DELETE'
        });
        
        showFlashMessage('Plasmid deleted successfully', 'success');
        await loadPlasmids();
        
    } catch (error) {
        showFlashMessage(`Failed to delete plasmid: ${error.message}`, 'error');
    }
}

/**
 * Format date for display
 */
function formatDate(dateString) {
    return euDate(dateString, true);
}

// Export functions for use in HTML
window.initPlasmids = initPlasmids;
window.viewPlasmid = viewPlasmid;
window.closePlasmidModal = closePlasmidModal;
window.exportPlasmid = exportPlasmid;
window.deletePlasmid = deletePlasmid;
window.savePlasmidMetadata = savePlasmidMetadata;
window.addPlasmidShare = addPlasmidShare;
window.removePlasmidShare = removePlasmidShare;
