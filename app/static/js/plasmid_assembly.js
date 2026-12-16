/**
 * Plasmid Assembly JavaScript
 * Handles the workflow for assembling cassettes into backbones
 */

let backbones = [];
let cassettes = [];
let pendingCassetteId = null;  // cassette to auto-select once compatible list loads
let selectedBackbone = null;
let selectedCassettes = [];
let cassetteOrientations = [];  // Track orientation for each cassette
let simulationResult = null;

/**
 * How many cassettes a backbone takes.
 *
 * Backbone.to_dict() calls this `cassette_slots`; two endpoints that build
 * their own payloads (cassettes.py, guide_designer.py) call it `slot_count`.
 * This page reads the list endpoint, which sends `cassette_slots`, so every
 * bare `selectedBackbone.slot_count` here was undefined: the preview read
 * "1 / undefined", `for (i = 0; i < undefined)` drew no slots at all so the
 * orientation buttons never appeared, and `length >= undefined` is false so
 * the guard against overfilling a one-slot acceptor never fired. Asked once,
 * in one place, and answered under either name.
 */
function slotCount(backbone) {
    if (!backbone) return 0;
    const n = backbone.slot_count != null ? backbone.slot_count : backbone.cassette_slots;
    return Number.isFinite(n) ? n : 0;
}

/**
 * Initialize the plasmid assembly page
 */
async function initPlasmidAssembly() {
    // Check for URL parameters to pre-select backbone and cassette
    const urlParams = new URLSearchParams(window.location.search);
    const backboneId = urlParams.get('backbone');
    const cassetteId = urlParams.get('cassette');
    
    await loadBackbones();
    
    // Remember a cassette to auto-select once compatible cassettes are loaded
    // for whichever backbone the user picks (the link from a Level 2 cassette
    // passes only ?cassette=, letting the user choose the acceptor backbone).
    if (cassetteId) {
        pendingCassetteId = cassetteId;
    }

    // If backbone ID is provided, auto-select it
    if (backboneId) {
        const backbone = backbones.find(b => b.id === backboneId);
        if (backbone) {
            await selectBackbone(backbone);
        }
    }
}

/**
 * Load all available backbones
 */
async function loadBackbones() {
    const container = document.getElementById('backboneList');
    container.innerHTML = '<div class="loading-spinner">Loading backbones...</div>';

    try {
        const response = await apiRequest('/api/backbones');
        backbones = response.backbones || [];
        renderBackbones();
    } catch (error) {
        container.innerHTML = `
            <div class="error-state">
                <div class="error-message">Failed to load backbones: ${escapeHtml(error.message)}</div>
                <button class="btn btn-primary" onclick="loadBackbones()">Try Again</button>
            </div>
        `;
    }
}

/**
 * Render backbone selection list
 */
function renderBackbones() {
    const container = document.getElementById('backboneList');

    if (backbones.length === 0) {
        container.innerHTML = `
            <div class="text-muted" style="padding: 1rem;">
                No backbones available. <a href="/backbones">Upload a backbone</a> first.
            </div>
        `;
        return;
    }

    container.innerHTML = '';
    backbones.forEach(backbone => {
        const item = document.createElement('div');
        item.className = 'selection-item';
        if (selectedBackbone && selectedBackbone.id === backbone.id) {
            item.classList.add('selected');
        }

        item.innerHTML = `
            <div class="item-name">${escapeHtml(backbone.description && !backbone.description.toLowerCase().includes('synthetic') ? `${backbone.description} (${backbone.name})` : backbone.name)}</div>
            <div class="item-meta">
                <span>${backbone.size || backbone.length || 0} bp</span>
                <span>${slotCount(backbone)} slot${slotCount(backbone) !== 1 ? 's' : ''}</span>
            </div>
        `;

        item.onclick = () => selectBackbone(backbone);
        container.appendChild(item);
    });
}

/**
 * Select a backbone
 */
async function selectBackbone(backbone) {
    selectedBackbone = backbone;
    selectedCassettes = [];
    cassetteOrientations = [];
    simulationResult = null;

    renderBackbones();
    await loadCompatibleCassettes();
    updatePreview();
}

/**
 * Load cassettes compatible with selected backbone
 */
async function loadCompatibleCassettes() {
    const container = document.getElementById('cassetteList');
    container.innerHTML = '<div class="loading-spinner">Loading compatible cassettes...</div>';

    try {
        const response = await apiRequest(`/api/backbones/${selectedBackbone.id}/compatible-cassettes`);
        // Extract cassette objects from the compatibility results
        const compatibleResults = response.compatible_cassettes || [];
        cassettes = compatibleResults.map(item => ({
            ...item.cassette,
            compatibility: item.compatibility
        }));
        renderCassettes();

        // Auto-select a cassette requested via ?cassette= once it appears in the
        // compatible list for the chosen backbone.
        if (pendingCassetteId) {
            const pending = cassettes.find(c => c.id === pendingCassetteId);
            if (pending && !selectedCassettes.some(c => c.id === pending.id)) {
                toggleCassette(pending);
                pendingCassetteId = null;
            }
        }
    } catch (error) {
        container.innerHTML = `
            <div class="error-state">
                <div class="error-message">Failed to load cassettes: ${escapeHtml(error.message)}</div>
            </div>
        `;
    }
}

/**
 * Render cassette selection list
 */
function renderCassettes() {
    const container = document.getElementById('cassetteList');

    if (cassettes.length === 0) {
        container.innerHTML = `
            <div class="text-muted" style="padding: 1rem;">
                No compatible cassettes found. <a href="/assembly">Create a cassette</a> first.
            </div>
        `;
        return;
    }

    container.innerHTML = '';
    cassettes.forEach(cassette => {
        const item = document.createElement('div');
        item.className = 'selection-item';
        if (selectedCassettes.some(c => c.id === cassette.id)) {
            item.classList.add('selected');
        }

        // Extract overhangs from assembled sequence (first 4 and last 4 bases)
        const overhang5 = cassette.assembled_sequence ? cassette.assembled_sequence.substring(0, 4) : 'N/A';
        const overhang3 = cassette.assembled_sequence ? cassette.assembled_sequence.substring(cassette.assembled_sequence.length - 4) : 'N/A';
        const compatScore = cassette.compatibility ? cassette.compatibility.score : 100;

        item.innerHTML = `
            <div class="item-name">${escapeHtml(cassette.name)}</div>
            <div class="item-meta">
                <span>${cassette.length || cassette.assembled_sequence.length} bp</span>
                <span>5': ${overhang5}</span>
                <span>3': ${overhang3}</span>
                <span>Score: ${compatScore}%</span>
            </div>
        `;

        item.onclick = () => toggleCassette(cassette);
        container.appendChild(item);
    });
}

/**
 * Toggle cassette selection
 */
function toggleCassette(cassette) {
    const index = selectedCassettes.findIndex(c => c.id === cassette.id);
    
    if (index >= 0) {
        selectedCassettes.splice(index, 1);
        cassetteOrientations.splice(index, 1);
    } else {
        // Check if we can add more cassettes
        if (selectedCassettes.length >= slotCount(selectedBackbone)) {
            showFlashMessage(`This backbone only has ${slotCount(selectedBackbone)} slot(s)`, 'warning');
            return;
        }
        selectedCassettes.push(cassette);
        
        // Determine default orientation based on compatibility
        const defaultOrientation = cassette.compatibility && cassette.compatibility.orientation 
            ? cassette.compatibility.orientation 
            : 'forward';
        cassetteOrientations.push(defaultOrientation);
    }

    simulationResult = null;
    renderCassettes();
    updatePreview();
}

/**
 * Update assembly preview
 */
function updatePreview() {
    const preview = document.getElementById('assemblyPreview');
    
    if (!selectedBackbone || selectedCassettes.length === 0) {
        preview.style.display = 'none';
        return;
    }

    preview.style.display = 'block';

    // Update stats
    document.getElementById('previewBackboneName').textContent = selectedBackbone.name;
    document.getElementById('previewSlotCount').textContent = 
        `${selectedCassettes.length} / ${slotCount(selectedBackbone)}`;
    
    // The size comes from the simulation, which splices the real sequences. It
    // is NOT recomputed here. The browser used to add the backbone's whole
    // length to the cassettes': that counted the stuffer the digest throws
    // away, and counted each 4 bp fusion scar twice, so it read 82-84 bp over
    // for a single-cassette build and disagreed with the figure the simulation
    // printed a few lines further down the same page. One calculation, in the
    // one place that owns it.
    const sizeCell = document.getElementById('previewSize');
    if (simulationResult && simulationResult.success) {
        sizeCell.textContent = `${simulationResult.expected_length} bp`;
        sizeCell.title = 'From the simulated digest and ligation';
    } else {
        sizeCell.textContent = '—';
        sizeCell.title = 'Known once the assembly has been simulated';
    }

    // Render cassette slots
    renderCassetteSlots();

    // Update assemble button state
    const assembleBtn = document.getElementById('assembleBtn');
    assembleBtn.disabled = !simulationResult || !simulationResult.success;

    scheduleSimulation();
}

/**
 * Run the simulation by itself once a backbone and its cassettes are chosen.
 *
 * Simulating writes nothing: it digests and ligates in memory and reports what
 * would come out. There is no reason to make someone ask for that, and a real
 * reason not to - while it had not been asked for, the page had no size to
 * show and used to show a guess instead. Assembling stays a deliberate click,
 * because that one writes a named plasmid into a library everyone reads.
 *
 * Keyed on the selection so a failed simulation is not retried in a loop, and
 * debounced so picking four cassettes is one request rather than four.
 */
let autoSimulateTimer = null;
let autoSimulateKey = null;

function selectionKey() {
    if (!selectedBackbone) return '';
    return selectedBackbone.id + '|' + selectedCassettes
        .map((c, i) => `${c.id}:${cassetteOrientations[i]}`).join(',');
}

function scheduleSimulation() {
    if (!selectedBackbone || selectedCassettes.length === 0) return;
    const key = selectionKey();
    if (simulationResult || key === autoSimulateKey) return;
    clearTimeout(autoSimulateTimer);
    autoSimulateTimer = setTimeout(() => {
        autoSimulateKey = key;
        simulateAssembly();
    }, 250);
}

/**
 * Render cassette slot assignments
 */
function renderCassetteSlots() {
    const container = document.getElementById('cassetteSlots');
    container.innerHTML = '';

    for (let i = 0; i < Math.max(slotCount(selectedBackbone), selectedCassettes.length); i++) {
        const cassette = selectedCassettes[i];
        const orientation = cassetteOrientations[i] || 'forward';
        const slot = document.createElement('div');
        slot.className = 'slot-item';
        
        if (cassette) {
            slot.classList.add('filled');
            // Extract overhangs from assembled sequence
            const overhang5 = cassette.assembled_sequence ? cassette.assembled_sequence.substring(0, 4) : 'N/A';
            const overhang3 = cassette.assembled_sequence ? cassette.assembled_sequence.substring(cassette.assembled_sequence.length - 4) : 'N/A';
            
            // Check which orientations are compatible
            const compatibility = cassette.compatibility || {};
            const details = compatibility.details || {};
            const slotDetails = details[`slot_${i + 1}`] || {};
            const forwardCompatible = slotDetails.forward ? slotDetails.forward.compatible : true;
            const reverseCompatible = slotDetails.reverse ? slotDetails.reverse.compatible : false;
            
            slot.innerHTML = `
                <div class="slot-number">${i + 1}</div>
                <div class="slot-info">
                    <div class="slot-cassette-name">${escapeHtml(cassette.name)}</div>
                    <div class="slot-overhangs">5': ${overhang5} → 3': ${overhang3}</div>
                    <div class="slot-orientation">
                        <span class="orientation-label">Orientation:</span>
                        <button 
                            class="orientation-btn ${orientation === 'forward' ? 'active' : ''} ${!forwardCompatible ? 'disabled' : ''}" 
                            onclick="setOrientation(${i}, 'forward')"
                            ${!forwardCompatible ? 'disabled' : ''}
                            title="${forwardCompatible ? 'Forward orientation' : 'Not compatible in forward orientation'}">
                            ${glyph('arrow-right')} Forward
                        </button>
                        <button 
                            class="orientation-btn ${orientation === 'reverse' ? 'active' : ''} ${!reverseCompatible ? 'disabled' : ''}" 
                            onclick="setOrientation(${i}, 'reverse')"
                            ${!reverseCompatible ? 'disabled' : ''}
                            title="${reverseCompatible ? 'Reverse complement orientation' : 'Not compatible in reverse orientation'}">
                            ${glyph('arrow-left')} Reverse
                        </button>
                    </div>
                </div>
                <div class="slot-actions">
                    <button class="btn btn-secondary" onclick="removeCassette(${i})">Remove</button>
                </div>
            `;
        } else {
            slot.innerHTML = `
                <div class="slot-number">${i + 1}</div>
                <div class="slot-info">
                    <div class="text-muted">Empty slot</div>
                </div>
            `;
        }

        container.appendChild(slot);
    }
}

/**
 * Set orientation for a cassette slot
 */
function setOrientation(slotIndex, orientation) {
    if (slotIndex < cassetteOrientations.length) {
        cassetteOrientations[slotIndex] = orientation;
        simulationResult = null;
        renderCassetteSlots();
    }
}

/**
 * Remove cassette from slot
 */
function removeCassette(index) {
    selectedCassettes.splice(index, 1);
    cassetteOrientations.splice(index, 1);
    simulationResult = null;
    renderCassettes();
    updatePreview();
}

/**
 * Simulate assembly before performing it
 */
async function simulateAssembly() {
    const btn = document.getElementById('simulateBtn');
    const messagesContainer = document.getElementById('compatibilityMessages');
    
    btn.disabled = true;
    btn.innerHTML = '<img class="tt-glyph" src="/static/trellis/glyphs/cassette.svg" alt=""> Simulating...';
    messagesContainer.innerHTML = '<div class="loading-spinner">Simulating assembly...</div>';

    try {
        const response = await apiRequest('/api/plasmids/simulate', {
            method: 'POST',
            body: JSON.stringify({
                backbone_id: selectedBackbone.id,
                cassette_ids: selectedCassettes.map(c => c.id),
                orientations: cassetteOrientations
            })
        });

        simulationResult = response;
        renderSimulationResult();
    } catch (error) {
        messagesContainer.innerHTML = `
            <div class="compatibility-error">
                <strong>Simulation Failed:</strong> ${escapeHtml(error.message)}
            </div>
        `;
        simulationResult = null;
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<img class="tt-glyph" src="/static/trellis/glyphs/cassette.svg" alt=""> Simulate Assembly';
        updatePreview();
    }
}

/**
 * Render simulation result
 */
function renderSimulationResult() {
    const container = document.getElementById('compatibilityMessages');
    
    if (!simulationResult) {
        container.innerHTML = '';
        return;
    }

    let html = '';

    if (simulationResult.success) {
        html += `
            <div class="alert alert-success">
                <strong>${glyph('check')} Assembly Valid</strong><br>
                Expected plasmid size: ${simulationResult.expected_length} bp<br>
                Features: ${simulationResult.feature_count} total
            </div>
        `;
    } else {
        html += `
            <div class="compatibility-error">
                <strong>${glyph('close')} Assembly Invalid</strong><br>
                ${escapeHtml(simulationResult.error || 'Unknown error')}
            </div>
        `;
    }

    if (simulationResult.warnings && simulationResult.warnings.length > 0) {
        html += '<div class="compatibility-warning"><strong>Warnings:</strong><ul style="margin: 0.5rem 0 0 1.5rem;">';
        simulationResult.warnings.forEach(warning => {
            html += `<li>${escapeHtml(warning)}</li>`;
        });
        html += '</ul></div>';
    }

    container.innerHTML = html;
}

/**
 * Perform the actual assembly
 */
async function performAssembly() {
    if (!simulationResult || !simulationResult.success) {
        showFlashMessage('Please simulate the assembly first', 'warning');
        return;
    }

    // Prompt for plasmid name
    const plasmidName = prompt('Enter a name for the assembled plasmid:');
    if (!plasmidName || plasmidName.trim() === '') {
        return;
    }

    const modal = document.getElementById('assemblyResultModal');
    const content = document.getElementById('assemblyResultContent');
    
    modal.style.display = 'block';
    content.innerHTML = '<div class="loading-spinner">Assembling plasmid...</div>';

    try {
        const response = await apiRequest('/api/plasmids', {
            method: 'POST',
            body: JSON.stringify({
                name: plasmidName.trim(),
                backbone_id: selectedBackbone.id,
                cassette_ids: selectedCassettes.map(c => c.id),
                orientations: cassetteOrientations
            })
        });

        // Show concentration input form before showing full results
        showConcentrationForm(response);
    } catch (error) {
        content.innerHTML = `
            <div class="error-state">
                <div class="error-message">Assembly failed: ${escapeHtml(error.message)}</div>
                <button class="btn btn-primary" onclick="closeAssemblyResult()">Close</button>
            </div>
        `;
    }
}

/**
 * Show form to collect DNA concentrations before displaying reaction mix.
 * 
 * The reaction mix includes:
 * - The acceptor backbone (vector)
 * - Each individual Level 0 part plasmid from the cassettes (inserts)
 * 
 * Each part exists in its own Level 0 plasmid vector. The user enters the
 * total plasmid size and concentration for each to calculate the volume needed.
 */
/**
 * Which enzyme this assembly uses, and between which levels — the server's
 * answer, not a second guess at it.
 *
 * This was worked out here from `selectedBackbone.level === '2'`, a field that
 * nothing ever writes: `Backbone.create()` has no `level` parameter and the
 * upload form has no box for it, so the test was false for every backbone in
 * every library and every Level 2 assembly was labelled BsaI — the wrong
 * enzyme, on a protocol someone pipettes from, saved into their dashboard and
 * reprinted by the calculator. The server decides this properly in
 * `services/plasmid_assembly.py::_determine_moclo_level` (the level if it is
 * recorded, else the enzyme of the backbone's sites, else a digest of the
 * sequence itself) and sends the answer in the response this page already
 * holds. Read it; do not re-derive it.
 */
function assemblyStrategy(result) {
    const plasmid = (result && result.plasmid) || result || {};
    return ((plasmid.metadata || {}).moclo_strategy) || {};
}


function showConcentrationForm(assemblyResult) {
    const content = document.getElementById('assemblyResultContent');
    const plasmid = assemblyResult.plasmid || assemblyResult;
    const plasmidName = plasmid.name || assemblyResult.name || 'Unnamed';

    const enzyme = assemblyStrategy(assemblyResult).enzyme;

    let fragmentRows = '';

    // Backbone (acceptor vector)
    const backboneSize = selectedBackbone ? selectedBackbone.size : 5000;
    fragmentRows += `
        <div class="conc-section-header">Acceptor Vector</div>
        <div class="conc-row">
            <div class="conc-name-col">
                <strong>${escapeHtml(selectedBackbone ? selectedBackbone.name : 'Backbone')}</strong>
                <span class="conc-meta">Acceptor vector · ${backboneSize} bp</span>
            </div>
            <div class="conc-input-col">
                <input type="number" class="conc-input" id="conc-backbone" value="" min="1" step="0.1" placeholder="ng/µL">
                <span class="conc-unit">ng/µL</span>
            </div>
        </div>`;

    // Collect all parts from all cassettes
    let partIndex = 0;
    selectedCassettes.forEach((cassette, cassetteIdx) => {
        fragmentRows += `<div class="conc-section-header">Cassette: ${escapeHtml(cassette.name)}</div>`;

        // Get parts from parts_metadata if available
        const parts = cassette.parts_metadata || [];
        
        if (parts.length > 0) {
            parts.forEach((part, pi) => {
                const insertSize = part.sequence_length || part.length || 0;
                // The server resolves the plasmid size (one rule, in
                // services/plasmid_size.py) and says whether it is the
                // library's or an estimate. No second copy of that rule here:
                // the two drifted apart, and a blank asks the person for the
                // number rather than inventing one.
                const defaultPlasmidSize = part.size || '';
                const sizeNote = !part.size
                    ? 'plasmid size not on record — enter it'
                    : (part.size_recorded === false ? 'estimated plasmid size' : '');
                const partType = part.part_type || 'Unknown';

                fragmentRows += `
                    <div class="conc-row">
                        <div class="conc-name-col">
                            <strong>${escapeHtml(part.part_name || 'Part ' + (pi+1))}</strong>
                            <span class="conc-meta">${escapeHtml(formatPartTypeLabel(partType))} · insert: ${insertSize} bp${
                                sizeNote ? ' · ' + escapeHtml(sizeNote) : ''}</span>
                        </div>
                        <div class="conc-input-col">
                            <div class="conc-field-pair">
                                <div>
                                    <label>Plasmid size (bp)</label>
                                    <input type="number" class="conc-input" id="conc-part-size-${partIndex}" value="${defaultPlasmidSize}" min="500">
                                </div>
                                <div>
                                    <label>Conc. (ng/µL)</label>
                                    <input type="number" class="conc-input" id="conc-part-conc-${partIndex}" value="" min="0.1" step="0.1" placeholder="ng/µL">
                                </div>
                            </div>
                        </div>
                    </div>`;
                partIndex++;
            });
        } else {
            // Fallback: no parts_metadata, treat cassette as a single fragment
            const cassetteSize = cassette.length || (cassette.assembled_sequence ? cassette.assembled_sequence.length : 3000);
            fragmentRows += `
                <div class="conc-row">
                    <div class="conc-name-col">
                        <strong>${escapeHtml(cassette.name)}</strong>
                        <span class="conc-meta">Level 1 cassette plasmid · ${cassetteSize} bp</span>
                    </div>
                    <div class="conc-input-col">
                        <div class="conc-field-pair">
                            <div>
                                <label>Plasmid size (bp)</label>
                                <input type="number" class="conc-input" id="conc-part-size-${partIndex}" value="${cassetteSize}" min="500">
                            </div>
                            <div>
                                <label>Conc. (ng/µL)</label>
                                <input type="number" class="conc-input" id="conc-part-conc-${partIndex}" value="" min="0.1" step="0.1" placeholder="ng/µL">
                            </div>
                        </div>
                    </div>
                </div>`;
            partIndex++;
        }
    });

    content.innerHTML = `
        <div class="alert alert-success">
            <h3 style="margin-bottom: 0.5rem;">${glyph('check')} Plasmid "${escapeHtml(plasmidName)}" Assembled Successfully!</h3>
            <p style="margin: 0;">Enter your DNA concentrations below to generate the reaction mix.</p>
        </div>

        <h3 style="margin: 1.5rem 0 0.75rem; font-size: 1.15rem;">Enter DNA Concentrations</h3>
        <p style="font-size: 0.9rem; color: var(--text-secondary); margin-bottom: 1rem;">
            Each Level 0 part is in its own plasmid vector. Enter the total plasmid size and your measured concentration.
            The volume accounts for the insert-to-plasmid size ratio — since the insert is only a small fraction of
            the total plasmid DNA, more volume is needed to deliver the desired fmol of insert to the ${enzyme} reaction.
        </p>

        <div class="conc-form" id="concForm">
            ${fragmentRows}
        </div>

        <div style="display: flex; gap: 0.75rem; margin-top: 1.5rem;">
            <button class="btn btn-primary" style="flex: 1;" onclick="generateReactionMix(window._lastAssemblyResult)">
                Calculate Reaction Mix
            </button>
            <button class="btn btn-secondary" style="flex: 0 0 auto;" onclick="generateReactionMix(window._lastAssemblyResult, true)">
                Skip (use 100 ng/µL)
            </button>
        </div>
    `;

    // Store data for calculation
    window._lastAssemblyResult = assemblyResult;
    window._totalPartCount = partIndex;
}

function formatPartTypeLabel(type) {
    const map = {
        'Coding': 'Coding',
        'NonCodingPromoter': 'Promoter',
        'NonCodingTerminator': 'Terminator',
        'NonCodingIntron': 'Intron',
        'NonCodingOther': 'Other',
        'ExpressionCassette': 'Expression Cassette'
    };
    return map[type] || type;
}

/**
 * Generate reaction mix table with user-provided concentrations
 */
function generateReactionMix(assemblyResult, useDefault) {
    // Gather backbone concentration
    const bbConcInput = document.getElementById('conc-backbone');
    const bbConc = useDefault ? 100 : parseFloat(bbConcInput.value);

    if (!useDefault && (!bbConc || bbConc <= 0)) {
        alert('Please enter the backbone concentration.');
        bbConcInput.focus();
        return;
    }

    // Gather part concentrations
    const totalParts = window._totalPartCount || 0;
    const partData = [];
    for (let i = 0; i < totalParts; i++) {
        const sizeInput = document.getElementById(`conc-part-size-${i}`);
        const concInput = document.getElementById(`conc-part-conc-${i}`);
        const size = parseFloat(sizeInput.value);
        const conc = useDefault ? 100 : parseFloat(concInput.value);

        if (!size || size <= 0) {
            alert('Enter the whole plasmid size (bp) for every part — it is what the mix is calculated from.');
            sizeInput.focus();
            return;
        }
        if (!useDefault && (!conc || conc <= 0)) {
            alert('Please enter all part concentrations.');
            concInput.focus();
            return;
        }
        partData.push({ size, conc });
    }

    renderAssemblyResult(assemblyResult, bbConc, partData);
}

/**
 * Render assembly result with per-part reaction mix
 */
function renderAssemblyResult(result, bbConc, partData) {
    const content = document.getElementById('assemblyResultContent');
    const plasmid = result.plasmid || result;
    const plasmidName = plasmid.name || result.name || 'Unnamed';
    const plasmidSize = plasmid.size || result.length || 0;
    const featureCount = (plasmid.features || []).length || result.feature_count || 0;

    const strategy = assemblyStrategy(result);
    const enzyme = strategy.enzyme;
    const levelLabel = strategy.level_label;

    // Generate reaction mix
    const vectorFmol = 40;
    // 1:3 acceptor vector : insert molar ratio (MoClo Protocol SOP).
    const insertFmol = 120;
    const totalVolume = 20;
    const bufferVol = 2;
    const atpVol = 0.2;
    const enzymeVol = 1;
    const ligaseVol = 1;

    // Calculate DNA volumes
    const backboneSize = selectedBackbone ? selectedBackbone.size : 5000;
    const backboneNg = (vectorFmol * backboneSize * 660) / 1000000;

    let dnaRows = '';
    let totalDnaVol = 0;
    // Each DNA's volume, mass and stock, to check every one can be pipetted.
    const dnaChecks = [];

    // Backbone row
    const bbVol = backboneNg / bbConc;
    totalDnaVol += bbVol;
    dnaChecks.push({ name: selectedBackbone ? selectedBackbone.name : 'Backbone', volume: bbVol, ng: backboneNg, conc: bbConc });
    dnaRows += `<tr>
        <td>${escapeHtml(selectedBackbone ? selectedBackbone.name : 'Backbone')} <em>(acceptor vector)</em></td>
        <td>${bbVol.toFixed(2)}</td>
        <td>${backboneNg.toFixed(1)} ng (${vectorFmol} fmol)</td>
        <td>${backboneSize} bp @ ${bbConc} ng/µL</td>
    </tr>`;

    // Individual parts from all cassettes
    // The insert is only a fraction of the total plasmid DNA.
    // To deliver the desired fmol of insert, we calculate based on the
    // total plasmid size (since 1 mol plasmid = 1 mol insert), and show
    // the insert fraction so users understand how much is actually insert.
    let partIdx = 0;
    selectedCassettes.forEach((cassette) => {
        const parts = cassette.parts_metadata || [];
        if (parts.length > 0) {
            parts.forEach((part) => {
                const pd = partData[partIdx];
                const insertSize = part.sequence_length || part.length || 0;
                // ng of total plasmid needed to deliver insertFmol of insert
                // (1 plasmid molecule contains 1 insert molecule)
                const plasmidNg = (insertFmol * pd.size * 660) / 1000000;
                const vol = plasmidNg / pd.conc;
                totalDnaVol += vol;
                dnaChecks.push({ name: part.part_name || 'Part', volume: vol, ng: plasmidNg, conc: pd.conc });
                // Calculate how much of that mass is actually the insert
                const insertFraction = insertSize > 0 ? (insertSize / pd.size) : 0;
                const insertNg = plasmidNg * insertFraction;
                const insertPct = (insertFraction * 100).toFixed(1);
                dnaRows += `<tr>
                    <td>${escapeHtml(part.part_name || 'Part')} <em>(${formatPartTypeLabel(part.part_type || '')}, insert ${insertSize} bp)</em></td>
                    <td>${vol.toFixed(2)}</td>
                    <td>${plasmidNg.toFixed(1)} ng total<br><small style="color: var(--text-secondary);">${insertNg.toFixed(1)} ng insert (${insertPct}%) = ${insertFmol} fmol</small></td>
                    <td>plasmid ${pd.size} bp @ ${pd.conc} ng/µL<br><small style="color: var(--text-secondary);">insert is ${insertPct}% of plasmid</small></td>
                </tr>`;
                partIdx++;
            });
        } else {
            const pd = partData[partIdx];
            const cassetteInsertSize = cassette.length || (cassette.assembled_sequence ? cassette.assembled_sequence.length : 0);
            const plasmidNg = (insertFmol * pd.size * 660) / 1000000;
            const vol = plasmidNg / pd.conc;
            totalDnaVol += vol;
            dnaChecks.push({ name: cassette.name, volume: vol, ng: plasmidNg, conc: pd.conc });
            const insertFraction = cassetteInsertSize > 0 ? (cassetteInsertSize / pd.size) : 0;
            const insertNg = plasmidNg * insertFraction;
            const insertPct = (insertFraction * 100).toFixed(1);
            dnaRows += `<tr>
                <td>${escapeHtml(cassette.name)} <em>(cassette plasmid)</em></td>
                <td>${vol.toFixed(2)}</td>
                <td>${plasmidNg.toFixed(1)} ng total<br><small style="color: var(--text-secondary);">${insertNg.toFixed(1)} ng insert (${insertPct}%) = ${insertFmol} fmol</small></td>
                <td>plasmid ${pd.size} bp @ ${pd.conc} ng/µL<br><small style="color: var(--text-secondary);">insert is ${insertPct}% of plasmid</small></td>
            </tr>`;
            partIdx++;
        }
    });

    const waterVol = totalVolume - bufferVol - atpVol - enzymeVol - ligaseVol - totalDnaVol;

    // A mix with a volume too small to pipette is shown as an error, not a
    // table with "0.00 µL" in it.
    const volumeCheck = ReactionVolumes.checkReaction({
        totalVolume,
        reagents: [
            { name: '10X rCutSmart Buffer', volume: bufferVol },
            { name: '100 mM ATP', volume: atpVol },
            { name: enzyme, volume: enzymeVol },
            { name: 'T4 DNA Ligase', volume: ligaseVol },
        ],
        dna: dnaChecks,
        fixedTotal: bufferVol + atpVol + enzymeVol + ligaseVol,
        dnaTotal: totalDnaVol,
    });

    content.innerHTML = `
        <div class="alert alert-success">
            <h3 style="margin-bottom: 0.5rem;">${glyph('check')} Plasmid Assembled Successfully!</h3>
            <p style="margin: 0;">Your plasmid "${escapeHtml(plasmidName)}" has been created.</p>
        </div>

        <div class="detail-info-grid" style="margin: 1.5rem 0; display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem;">
            <div style="background: var(--bg-color); padding: 1rem; border-radius: 0.375rem; text-align: center;">
                <div style="font-size: 0.875rem; color: var(--text-secondary);">Final Size</div>
                <div style="font-size: 1.5rem; font-weight: 600;">${plasmidSize} bp</div>
            </div>
            <div style="background: var(--bg-color); padding: 1rem; border-radius: 0.375rem; text-align: center;">
                <div style="font-size: 0.875rem; color: var(--text-secondary);">Features</div>
                <div style="font-size: 1.5rem; font-weight: 600;">${featureCount}</div>
            </div>
            <div style="background: var(--bg-color); padding: 1rem; border-radius: 0.375rem; text-align: center;">
                <div style="font-size: 0.875rem; color: var(--text-secondary);">Enzyme</div>
                <div style="font-size: 1.5rem; font-weight: 600;">${enzyme}</div>
            </div>
        </div>

        <h3 style="margin: 2rem 0 1rem; font-size: 1.25rem; border-bottom: 2px solid var(--border-color); padding-bottom: 0.5rem;">
            <img class="tt-glyph" src="/static/trellis/glyphs/protocol.svg" alt=""> Reaction Mix (${totalVolume} µL)
        </h3>
        <p style="font-size: 0.9rem; color: var(--text-secondary); margin-bottom: 1rem;">
            ${levelLabel} assembly using ${enzyme}. 1:3 vector:insert molar ratio (${vectorFmol} fmol vector : ${insertFmol} fmol each insert).
            Volume is calculated from total plasmid size since the insert is only a fraction of each plasmid's mass.
        </p>

        <details style="margin-bottom: 1.5rem; background: var(--bg-color); border: 1px solid var(--border-color); border-radius: 0.5rem; padding: 0.75rem 1rem;">
            <summary style="cursor: pointer; font-weight: 600; font-size: 0.9rem; color: var(--text-primary);"><img class="tt-glyph" src="/static/trellis/glyphs/ratio.svg" alt=""> Formula Explanation</summary>
            <div style="margin-top: 0.75rem; font-size: 0.85rem; line-height: 1.6; color: var(--text-secondary);">
                <p style="margin: 0 0 0.5rem;"><strong>Step 1 — Mass needed (ng):</strong></p>
                <code style="display: block; background: var(--surface-color, #f8f9fa); padding: 0.5rem 0.75rem; border-radius: 0.25rem; margin-bottom: 0.5rem; font-size: 0.85rem;">
                    ng = (fmol × size in bp × 660) ÷ 1,000,000
                </code>
                <ul style="margin: 0.25rem 0 0.75rem 1.25rem; padding: 0;">
                    <li><strong>fmol</strong> — desired moles of DNA (${vectorFmol} fmol for vector, ${insertFmol} fmol for each insert)</li>
                    <li><strong>size in bp</strong> — total plasmid size (not just the insert), because you pipette the whole plasmid</li>
                    <li><strong>660</strong> — average molecular weight of one base pair in daltons (g/mol)</li>
                    <li><strong>÷ 1,000,000</strong> — converts from femtomoles × daltons to nanograms (fmol × Da = 10⁻¹⁵ mol × g/mol = 10⁻¹⁵ g = 10⁻⁶ ng, so ÷10⁶)</li>
                </ul>
                <p style="margin: 0 0 0.5rem;"><strong>Step 2 — Volume to pipette (µL):</strong></p>
                <code style="display: block; background: var(--surface-color, #f8f9fa); padding: 0.5rem 0.75rem; border-radius: 0.25rem; margin-bottom: 0.5rem; font-size: 0.85rem;">
                    µL = ng ÷ concentration (ng/µL)
                </code>
                <ul style="margin: 0.25rem 0 0.75rem 1.25rem; padding: 0;">
                    <li><strong>ng</strong> — mass calculated in Step 1</li>
                    <li><strong>concentration</strong> — your measured DNA concentration (e.g. from Nanodrop)</li>
                </ul>
                <p style="margin: 0 0 0.5rem;"><strong>Why use total plasmid size?</strong></p>
                <p style="margin: 0;">
                    The insert is a small fraction of the total plasmid DNA. One molecule of plasmid contains exactly one
                    copy of the insert, so delivering ${insertFmol} fmol of plasmid = ${insertFmol} fmol of insert. But the mass you
                    pipette is based on the <em>whole</em> plasmid — most of it is vector backbone that gets cut away by ${enzyme}.
                    The insert percentage shown in each row tells you what fraction of the DNA mass is your actual insert.
                </p>
            </div>
        </details>

        ${!volumeCheck.ok ? ReactionVolumes.errorHtml(volumeCheck, { totalVolume, canChangeVolume: false }) : `
        <table style="width: 100%; border-collapse: collapse; font-size: 0.9rem;">
            <thead>
                <tr style="background: var(--primary-color); color: white;">
                    <th style="padding: 0.6rem 1rem; text-align: left;">Component</th>
                    <th style="padding: 0.6rem 1rem; text-align: left;">Volume (µL)</th>
                    <th style="padding: 0.6rem 1rem; text-align: left;">Amount</th>
                    <th style="padding: 0.6rem 1rem; text-align: left;">Notes</th>
                </tr>
            </thead>
            <tbody>
                <tr><td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">10X rCutSmart Buffer</td>
                    <td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">${bufferVol.toFixed(1)}</td>
                    <td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">1x final</td>
                    <td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">Thermo Fisher</td></tr>
                <tr><td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">100 mM ATP</td>
                    <td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">${atpVol.toFixed(2)}</td>
                    <td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">1 mM final</td>
                    <td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">Thermo Fisher</td></tr>
                ${dnaRows}
                <tr><td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">${enzyme}</td>
                    <td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">${enzymeVol.toFixed(1)}</td>
                    <td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">20 units</td>
                    <td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">Type IIS enzyme, 20,000 U/mL (NEB)</td></tr>
                <tr><td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">T4 DNA Ligase</td>
                    <td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">${ligaseVol.toFixed(2)}</td>
                    <td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">400 units</td>
                    <td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">400,000 U/mL (NEB)</td></tr>
                <tr><td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">MQ Water</td>
                    <td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">${waterVol < 0 ? '0.00' : waterVol.toFixed(2)}</td>
                    <td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">—</td>
                    <td style="padding: 0.5rem 1rem; border-bottom: 1px solid var(--border-color);">Molecular grade</td></tr>
                <tr style="font-weight: 700; background: var(--bg-color);">
                    <td style="padding: 0.6rem 1rem; border-top: 2px solid var(--primary-color);"><strong>Total</strong></td>
                    <td style="padding: 0.6rem 1rem; border-top: 2px solid var(--primary-color);"><strong>${totalVolume.toFixed(1)}</strong></td>
                    <td style="padding: 0.6rem 1rem; border-top: 2px solid var(--primary-color);"></td>
                    <td style="padding: 0.6rem 1rem; border-top: 2px solid var(--primary-color);"></td></tr>
            </tbody>
        </table>

        ${waterVol < 0 ? '<div style="background: #fef3c7; border: 1px solid #f59e0b; padding: 0.75rem; border-radius: 0.375rem; margin-top: 1rem; font-size: 0.875rem;"><strong><img class="tt-glyph" src="/static/trellis/glyphs/hazard.svg" alt=""> Warning:</strong> DNA volumes exceed reaction volume! Increase total volume or dilute your DNA.</div>' : ''}
        `}

        <div style="background: #dbeafe; padding: 1rem; border-radius: 0.5rem; margin-top: 1rem; font-size: 0.875rem;">
            <strong>Thermal cycling:</strong> 37°C (20 s), then 30 cycles of 37°C (5 min) / 16°C (5 min),
            then 37°C (10 min), 50°C (5 min), 80°C (5 min), hold 12°C.
        </div>

        <div style="display: flex; gap: 0.75rem; margin-top: 1.5rem; flex-wrap: wrap; align-items: center;">
            <button class="btn btn-success" id="saveAssemblyDashboard" style="flex: 1;">${glyph('star')} Save to dashboard</button>
            <a href="/plasmids" class="btn btn-primary" style="flex: 1; text-align: center;">View All Plasmids</a>
            <button class="btn btn-secondary" onclick="resetAndClose()" style="flex: 1;">Create Another</button>
        </div>
        <div id="saveAssemblyMsg" style="font-size: 0.85rem; color: var(--text-secondary); margin-top: 0.5rem;"></div>
    `;

    // Wire the Save-to-dashboard button: store the plasmid + this reaction
    // (plasmid-size fragments) so the user can revisit it and re-open the mix.
    const saveBtn = document.getElementById('saveAssemblyDashboard');
    if (saveBtn) {
        saveBtn.addEventListener('click', () => saveManualAssemblyToDashboard(result, strategy, saveBtn));
    }
}

/**
 * Save a manually-assembled plasmid (and its reaction fragment list) to the
 * user's dashboard. Mirrors the Guide Designer / plasmid-detail save so it shows
 * up in the dashboard "Saved" tab and can be re-opened in the calculator.
 */
async function saveManualAssemblyToDashboard(result, strategy, btn) {
    const plasmid = result.plasmid || result;
    const plasmidName = plasmid.name || result.name || 'Plasmid';
    // All three from the server. The level used to be read back out of the
    // enzyme, so a mislabelled reaction was saved mislabelled and re-opened
    // that way in the calculator weeks later.
    const enzyme = strategy.enzyme;
    const levelLabel = strategy.level_label;
    const level = strategy.moclo_level != null ? String(strategy.moclo_level) : '';

    // Build the reaction fragment list using PLASMID sizes (what the calculator
    // needs): backbone as the acceptor vector + each Level 0/1 part as an insert.
    const fragments = [];
    if (selectedBackbone) {
        fragments.push({
            name: selectedBackbone.name,
            size: selectedBackbone.size || 0,
            role: 'vector',
        });
    }
    (selectedCassettes || []).forEach(cassette => {
        const parts = cassette.parts_metadata || [];
        if (parts.length) {
            parts.forEach(part => {
                // The plasmid size as the server resolved it; null rather
                // than a locally invented number when it has none.
                fragments.push({
                    name: part.part_name || 'Part',
                    size: part.size || null,
                    size_recorded: part.size_recorded,
                    role: 'insert',
                });
            });
        } else {
            // A cassette with no parts snapshot: its own assembled length is
            // the insert, so the plasmid is unknown and is left to be filled
            // in rather than guessed here.
            const cl = cassette.length || (cassette.assembled_sequence ? cassette.assembled_sequence.length : 0);
            fragments.push({ name: cassette.name, size: cl || null,
                             size_recorded: false, role: 'insert' });
        }
    });

    const summary = {
        kind: 'plasmid',
        reactions: [{
            label: levelLabel || ('Level ' + level),
            level: level,
            enzyme: enzyme,
            fragments: fragments,
        }],
        records: { plasmid_id: plasmid.id || null },
    };
    const msg = document.getElementById('saveAssemblyMsg');
    try {
        if (btn) btn.disabled = true;
        await apiRequest('/api/me/saved', {
            method: 'POST',
            body: JSON.stringify({
                item_type: 'plasmid',
                title: plasmidName,
                ref_id: plasmid.id || null,
                summary: summary,
            }),
        });
        if (msg) msg.textContent = 'Saved to your dashboard.';
        showFlashMessage('Saved "' + plasmidName + '" to your dashboard.', 'success');
    } catch (e) {
        showFlashMessage(e.message || 'Failed to save to dashboard', 'error');
    } finally {
        if (btn) btn.disabled = false;
    }
}

/**
 * Close assembly result modal
 */
function closeAssemblyResult() {
    const modal = document.getElementById('assemblyResultModal');
    modal.style.display = 'none';
}

/**
 * Reset assembly and close modal
 */
function resetAndClose() {
    closeAssemblyResult();
    resetAssembly();
}

/**
 * Reset the assembly
 */
function resetAssembly() {
    selectedBackbone = null;
    selectedCassettes = [];
    cassetteOrientations = [];
    simulationResult = null;
    
    renderBackbones();
    document.getElementById('cassetteList').innerHTML = 
        '<div class="text-muted" style="padding: 1rem;">Select a backbone first</div>';
    document.getElementById('assemblyPreview').style.display = 'none';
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

// Export functions for use in HTML
window.initPlasmidAssembly = initPlasmidAssembly;
window.loadBackbones = loadBackbones;
window.selectBackbone = selectBackbone;
window.toggleCassette = toggleCassette;
window.removeCassette = removeCassette;
window.setOrientation = setOrientation;
window.simulateAssembly = simulateAssembly;
window.performAssembly = performAssembly;
window.closeAssemblyResult = closeAssemblyResult;
window.resetAndClose = resetAndClose;
window.resetAssembly = resetAssembly;
