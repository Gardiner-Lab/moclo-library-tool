/**
 * Main JavaScript file for MoClo Library Tool
 * Contains utility functions and common functionality
 */

// API base URL
const API_BASE_URL = '/api';

/**
 * A date as the lab writes it, day-first: 30-10-2026, or with its time (24-hour) 30-10-2026 16:40, in this
 * computer's time zone. Stamps from the database without a zone are UTC.
 */
function euDate(stamp, withTime = false) {
    if (!stamp) return '';
    const text = String(stamp);
    const d = /^\d{4}-\d\d-\d\d$/.test(text)
        ? new Date(`${text}T00:00:00`)
        : new Date(text.replace(' ', 'T') + (/[zZ]|[+-]\d\d:?\d\d$/.test(text) ? '' : 'Z'));
    if (Number.isNaN(d.getTime())) return text;
    const pad = (n) => String(n).padStart(2, '0');
    const day = `${pad(d.getDate())}-${pad(d.getMonth() + 1)}-${d.getFullYear()}`;
    return withTime ? `${day} ${pad(d.getHours())}:${pad(d.getMinutes())}` : day;
}

/**
 * Make an API request with proper error handling
 * @param {string} url - The API endpoint URL
 * @param {object} options - Fetch options
 * @returns {Promise<object>} - The response data
 */
async function apiRequest(url, options = {}) {
    try {
        const response = await fetch(url, {
            ...options,
            credentials: 'same-origin', // Include cookies for session management
            headers: {
                'Content-Type': 'application/json',
                ...options.headers,
            },
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || `HTTP error! status: ${response.status}`);
        }

        return data;
    } catch (error) {
        console.error('API request failed:', error);
        throw error;
    }
}

/**
 * Display an error message in a form
 * @param {string} elementId - The ID of the error message element
 * @param {string} message - The error message to display
 */
function showError(elementId, message) {
    const errorElement = document.getElementById(elementId);
    if (errorElement) {
        errorElement.textContent = message;
        errorElement.style.display = 'block';
    }
}

/**
 * Clear an error message
 * @param {string} elementId - The ID of the error message element
 */
function clearError(elementId) {
    const errorElement = document.getElementById(elementId);
    if (errorElement) {
        errorElement.textContent = '';
        errorElement.style.display = 'none';
    }
}

/**
 * Clear all error messages in a form
 * @param {HTMLFormElement} form - The form element
 */
function clearAllErrors(form) {
    const errorElements = form.querySelectorAll('.error-message');
    errorElements.forEach(element => {
        element.textContent = '';
        element.style.display = 'none';
    });

    const inputElements = form.querySelectorAll('.form-control');
    inputElements.forEach(element => {
        element.classList.remove('error');
    });
}

/**
 * Set loading state on a button
 * @param {HTMLButtonElement} button - The button element
 * @param {boolean} loading - Whether to show loading state
 */
function setButtonLoading(button, loading) {
    if (loading) {
        button.disabled = true;
        button.classList.add('loading');
        // Its contents as they are, so a button's glyph comes back with its label.
        button._originalContent = Array.from(button.childNodes);
    } else {
        button.disabled = false;
        button.classList.remove('loading');
        if (button._originalContent) {
            button.replaceChildren(...button._originalContent);
        }
    }
}

/**
 * Validate a form field
 * @param {HTMLInputElement} input - The input element
 * @returns {boolean} - Whether the field is valid
 */
function validateField(input) {
    const errorId = input.id + 'Error';
    clearError(errorId);
    input.classList.remove('error');

    if (!input.value.trim()) {
        showError(errorId, `${input.labels[0]?.textContent || 'This field'} is required`);
        input.classList.add('error');
        return false;
    }

    if (input.minLength && input.minLength > 0 && input.value.length < input.minLength) {
        showError(errorId, `${input.labels[0]?.textContent || 'This field'} must be at least ${input.minLength} characters`);
        input.classList.add('error');
        return false;
    }

    if (input.maxLength && input.maxLength > 0 && input.value.length > input.maxLength) {
        showError(errorId, `${input.labels[0]?.textContent || 'This field'} must be at most ${input.maxLength} characters`);
        input.classList.add('error');
        return false;
    }

    return true;
}

/**
 * Show a flash message
 * @param {string} message - The message to display
 * @param {string} category - The message category (success, error, warning, info)
 */
function showFlashMessage(message, category = 'info') {
    const container = document.querySelector('.main-content .container');
    if (!container) return;

    const alert = document.createElement('div');
    alert.className = `alert alert-${category}`;
    alert.textContent = message;

    // Insert at the beginning of the container
    container.insertBefore(alert, container.firstChild);

    // Auto-dismiss after 5 seconds
    setTimeout(() => {
        alert.style.opacity = '0';
        alert.style.transition = 'opacity 0.3s';
        setTimeout(() => alert.remove(), 300);
    }, 5000);
}

// Export functions for use in other modules
window.apiRequest = apiRequest;
window.showError = showError;
window.clearError = clearError;
window.clearAllErrors = clearAllErrors;
window.setButtonLoading = setButtonLoading;
window.validateField = validateField;
window.showFlashMessage = showFlashMessage;

/**
 * The row of buttons under a modal's title: made once, below the title and the close button.
 */
function modalActionsBar(header) {
    let bar = header.querySelector('.modal-header-actions');
    if (!bar) {
        bar = document.createElement('div');
        bar.className = 'modal-header-actions';
        header.appendChild(bar);
    }
    return bar;
}
window.modalActionsBar = modalActionsBar;

/**
 * Text as text: anything written by a person (a part name, a description, a message echoed
 * back by the server) must go through this before being put into innerHTML, or markup in it
 * becomes part of the page. Several pages carry their own copy of this; this one is loaded
 * on every page, so a page that has no copy of its own still has it.
 *
 * A missing value reads as nothing, not as the word "undefined".
 */
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text == null ? '' : String(text);
    return div.innerHTML;
}

/**
 * Keep a list page current without a Refresh button: reload it, quietly, when the tab is shown again
 * (back from another tab or window), as someone else may have added or removed something meanwhile.
 * Not more than once in 15 seconds, so flicking between tabs does not refetch each time.
 */
function reloadWhenShown(reload) {
    let last = Date.now();
    document.addEventListener('visibilitychange', () => {
        if (document.visibilityState !== 'visible' || Date.now() - last < 15000) return;
        last = Date.now();
        reload();
    });
}

/**
 * One of the suite's icons (static/trellis/glyphs/NAME.svg), in place of a typed symbol: glyph('close')
 * gives its markup, for the pages that build theirs as text; glyphEl('close') gives the element itself.
 * The address follows main.js's own, which the page took from url_for, so it holds under a URL prefix
 * as the templates' links do.
 */
const STATIC_ROOT = (() => {
    const src = document.currentScript && document.currentScript.src;
    const found = src && new URL(src, location.href).pathname.match(/^(.*)\/js\/main\.js$/);
    return found ? found[1] : '/static';
})();
function glyphSrc(name) {
    return `${STATIC_ROOT}/trellis/glyphs/${name}.svg`;
}
function glyph(name) {
    return `<img class="tt-glyph" src="${glyphSrc(name)}" alt="">`;
}
function glyphEl(name) {
    const img = document.createElement('img');
    img.className = 'tt-glyph';
    img.src = glyphSrc(name);
    img.alt = '';
    return img;
}
window.glyph = glyph;
window.glyphEl = glyphEl;
