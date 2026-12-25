/**
 * LeadFinder — Modern Frontend Application Logic
 */

const API_BASE = '/api';

// Global state
const state = {
  leads: [],
  filteredLeads: [],
  stats: null,
  activeJobId: null,
  pollingInterval: null,
  activeFilter: 'ALL',
  searchQuery: '',
  sortBy: 'score',
  sortOrder: 'desc',
  selectedBusiness: null,
};

// DOM Elements
const elements = {
  // Stats
  totalBusinesses: document.getElementById('statTotalBusinesses'),
  hotLeads: document.getElementById('statHotLeads'),
  noWebsite: document.getElementById('statNoWebsite'),
  emailsFound: document.getElementById('statEmailsFound'),
  avgScore: document.getElementById('statAvgScore'),

  // Search Form
  searchForm: document.getElementById('searchForm'),
  inputNiche: document.getElementById('inputNiche'),
  inputLocation: document.getElementById('inputLocation'),
  inputRadius: document.getElementById('inputRadius'),
  inputLimit: document.getElementById('inputLimit'),
  selectProvider: document.getElementById('selectProvider'),
  checkNoWebsite: document.getElementById('checkNoWebsite'),
  checkPhone: document.getElementById('checkPhone'),
  checkEmail: document.getElementById('checkEmail'),
  btnSubmitSearch: document.getElementById('btnSubmitSearch'),

  // Progress Panel
  progressPanel: document.getElementById('progressPanel'),
  progressAction: document.getElementById('progressAction'),
  progressBarFill: document.getElementById('progressBarFill'),
  progressPct: document.getElementById('progressPct'),
  progressTotal: document.getElementById('progressTotal'),
  progressProcessed: document.getElementById('progressProcessed'),
  progressDuplicates: document.getElementById('progressDuplicates'),
  liveLogsTerminal: document.getElementById('liveLogsTerminal'),

  // Table
  leadsTableBody: document.getElementById('leadsTableBody'),
  tableSearchInput: document.getElementById('tableSearchInput'),
  tableCountLabel: document.getElementById('tableCountLabel'),
  filterPills: document.querySelectorAll('.pill-btn'),

  // Search Form toggles
  checkClearBeforeSearch: document.getElementById('checkClearBeforeSearch'),

  // Exports & Actions
  btnClearData: document.getElementById('btnClearData'),
  btnExportCsv: document.getElementById('btnExportCsv'),
  btnExportXlsx: document.getElementById('btnExportXlsx'),
  btnExportJson: document.getElementById('btnExportJson'),

  // Lead Drawer
  leadModal: document.getElementById('leadModal'),
  btnCloseDrawer: document.getElementById('btnCloseDrawer'),
  drawerBizName: document.getElementById('drawerBizName'),
  drawerCategory: document.getElementById('drawerCategory'),
  drawerPriorityBadge: document.getElementById('drawerPriorityBadge'),
  drawerScoreOverall: document.getElementById('drawerScoreOverall'),
  drawerWebsiteOpp: document.getElementById('drawerWebsiteOpp'),
  drawerBizStrength: document.getElementById('drawerBizStrength'),
  drawerContactScore: document.getElementById('drawerContactScore'),
  drawerReasonsList: document.getElementById('drawerReasonsList'),
  drawerPitchesList: document.getElementById('drawerPitchesList'),
  drawerPhone: document.getElementById('drawerPhone'),
  drawerEmail: document.getElementById('drawerEmail'),
  drawerWebsite: document.getElementById('drawerWebsite'),
  drawerAddress: document.getElementById('drawerAddress'),
  drawerCms: document.getElementById('drawerCms'),
  drawerSsl: document.getElementById('drawerSsl'),
  drawerSocials: document.getElementById('drawerSocials'),
  btnEnrichLead: document.getElementById('btnEnrichLead'),
  btnOpenMaps: document.getElementById('btnOpenMaps'),
};

// ==========================================================================
// Initialization
// ==========================================================================
document.addEventListener('DOMContentLoaded', () => {
  initEventListeners();
  fetchStats();
  fetchLeads();
});

function initEventListeners() {
  // Search Form Submit
  if (elements.searchForm) {
    elements.searchForm.addEventListener('submit', handleSearchSubmit);
  }

  // Result filters and provider switch
  [elements.checkNoWebsite, elements.checkPhone, elements.checkEmail].forEach(box => {
    box.addEventListener('change', applyFiltersAndRender);
  });
  elements.selectProvider.addEventListener('change', () => {
    fetchStats();
    fetchLeads();
  });

  // Preset Chips
  document.querySelectorAll('.preset-niche').forEach(chip => {
    chip.addEventListener('click', () => {
      elements.inputNiche.value = chip.dataset.val;
    });
  });

  document.querySelectorAll('.preset-loc').forEach(chip => {
    chip.addEventListener('click', () => {
      elements.inputLocation.value = chip.dataset.val;
    });
  });

  // Preset Limits & MAX
  const limitBadge = document.getElementById('limitBadge');
  const btnSetMaxLimit = document.getElementById('btnSetMaxLimit');

  function updateLimitBadge(val) {
    if (!limitBadge) return;
    const num = parseInt(val) || 0;
    if (num >= 1000) {
      limitBadge.textContent = '⚡ All Available (Max)';
      limitBadge.style.color = '#38bdf8';
    } else {
      limitBadge.textContent = `${num} Leads Target`;
      limitBadge.style.color = 'var(--text-secondary)';
    }
  }

  if (elements.inputLimit) {
    elements.inputLimit.addEventListener('input', (e) => {
      updateLimitBadge(e.target.value);
    });
    updateLimitBadge(elements.inputLimit.value);
  }

  if (btnSetMaxLimit) {
    btnSetMaxLimit.addEventListener('click', () => {
      elements.inputLimit.value = 1000;
      updateLimitBadge(1000);
    });
  }

  document.querySelectorAll('.preset-limit').forEach(chip => {
    chip.addEventListener('click', () => {
      elements.inputLimit.value = chip.dataset.val;
      updateLimitBadge(chip.dataset.val);
    });
  });

  // Table Search Filter
  if (elements.tableSearchInput) {
    elements.tableSearchInput.addEventListener('input', (e) => {
      state.searchQuery = e.target.value.toLowerCase().trim();
      applyFiltersAndRender();
    });
  }

  // Priority Filter Pills
  elements.filterPills.forEach(pill => {
    pill.addEventListener('click', () => {
      elements.filterPills.forEach(p => p.classList.remove('active'));
      pill.classList.add('active');
      state.activeFilter = pill.dataset.filter;
      applyFiltersAndRender();
    });
  });

  // Clear Leads Action
  if (elements.btnClearData) {
    elements.btnClearData.addEventListener('click', async () => {
      if (confirm('Are you sure you want to clear current leads from the database to start fresh? Make sure you have exported your data first.')) {
        await clearAllLeadsData(true);
      }
    });
  }

  // Exports
  if (elements.btnExportCsv) elements.btnExportCsv.addEventListener('click', () => triggerExport('csv'));
  if (elements.btnExportXlsx) elements.btnExportXlsx.addEventListener('click', () => triggerExport('xlsx'));
  if (elements.btnExportJson) elements.btnExportJson.addEventListener('click', () => triggerExport('json'));

  // Drawer Close
  if (elements.btnCloseDrawer) {
    elements.btnCloseDrawer.addEventListener('click', closeLeadDrawer);
  }
  if (elements.leadModal) {
    elements.leadModal.addEventListener('click', (e) => {
      if (e.target === elements.leadModal) closeLeadDrawer();
    });
  }

  // Drawer Enrich Button
  if (elements.btnEnrichLead) {
    elements.btnEnrichLead.addEventListener('click', handleEnrichSelected);
  }
}

// ==========================================================================
// API Calls
// ==========================================================================

// Demo records are only listed while the demo provider is selected
function isDemoMode() {
  return elements.selectProvider.value === 'mock';
}

// Fetch Dashboard Counters
async function fetchStats() {
  try {
    const res = await fetch(`${API_BASE}/stats?include_mock=${isDemoMode()}`);
    if (res.ok) {
      state.stats = await res.json();
      renderStats();
    }
  } catch (err) {
    console.error('Failed to fetch stats:', err);
  }
}

function renderStats() {
  if (!state.stats) return;
  if (elements.totalBusinesses) elements.totalBusinesses.textContent = state.stats.total_businesses.toLocaleString();
  if (elements.hotLeads) elements.hotLeads.textContent = state.stats.hot_leads.toLocaleString();
  if (elements.noWebsite) elements.noWebsite.textContent = state.stats.no_website_count.toLocaleString();
  if (elements.emailsFound) elements.emailsFound.textContent = state.stats.emails_found_count.toLocaleString();
  if (elements.avgScore) elements.avgScore.textContent = `${state.stats.avg_score}/100`;
}

// Fetch Leads
async function fetchLeads() {
  try {
    const res = await fetch(`${API_BASE}/leads?limit=5000&include_mock=${isDemoMode()}`);
    if (res.ok) {
      state.leads = await res.json();
      applyFiltersAndRender();
    }
  } catch (err) {
    console.error('Failed to fetch leads:', err);
  }
}

// Clear All Leads Data
async function clearAllLeadsData(showNotification = true) {
  try {
    const res = await fetch(`${API_BASE}/leads/all`, { method: 'DELETE' });
    if (res.ok) {
      state.leads = [];
      state.filteredLeads = [];
      state.stats = {
        total_businesses: 0,
        hot_leads: 0,
        high_leads: 0,
        medium_leads: 0,
        low_leads: 0,
        no_website_count: 0,
        emails_found_count: 0,
        phones_found_count: 0,
        avg_score: 0.0,
        total_searches: 0,
      };
      renderStats();
      renderTable();
      fetchStats();
      if (showNotification) {
        alert('Database cleared successfully! Ready for your new search.');
      }
    }
  } catch (err) {
    console.error('Error clearing leads data:', err);
  }
}

// ==========================================================================
// Search Pipeline
// ==========================================================================
async function handleSearchSubmit(e) {
  e.preventDefault();

  const query = elements.inputNiche.value.trim();
  const location = elements.inputLocation.value.trim();
  const radius = parseInt(elements.inputRadius.value) || 25;
  const limit = parseInt(elements.inputLimit.value) || 20;
  const provider = elements.selectProvider.value;

  if (!query || !location) {
    alert('Please enter both niche and location');
    return;
  }

  // If user checked "Clear previous leads for new search", wipe database first
  if (elements.checkClearBeforeSearch && elements.checkClearBeforeSearch.checked) {
    await clearAllLeadsData(false);
  }

  const payload = {
    query,
    location,
    radius,
    limit,
    provider,
    expand_queries: true,
  };

  // Disable button and show progress panel
  elements.btnSubmitSearch.disabled = true;
  elements.btnSubmitSearch.innerHTML = `<div class="spinner"></div> Searching...`;
  elements.progressPanel.classList.add('active');
  setSpinner(true);
  elements.progressBarFill.style.width = '5%';
  elements.progressPct.textContent = '5%';
  elements.progressAction.textContent = `Initializing search for ${query} in ${location}...`;
  elements.liveLogsTerminal.innerHTML = `<div>[00:00:00] Initializing search job...</div>`;

  try {
    const res = await fetch(`${API_BASE}/search`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    if (res.ok) {
      const job = await res.json();
      state.activeJobId = job.id;
      startPollingJob(job.id);
    } else {
      const err = await res.json();
      alert(`Search failed to start: ${err.detail || 'Unknown error'}`);
      resetSearchButton();
    }
  } catch (err) {
    console.error('Error starting search:', err);
    alert('Failed to connect to LeadFinder server');
    resetSearchButton();
  }
}

function startPollingJob(jobId) {
  if (state.pollingInterval) clearInterval(state.pollingInterval);

  state.pollingInterval = setInterval(async () => {
    try {
      const res = await fetch(`${API_BASE}/search/${jobId}`);
      if (res.ok) {
        const job = await res.json();
        updateProgressUI(job);

        if (job.status === 'COMPLETED' || job.status === 'FAILED') {
          clearInterval(state.pollingInterval);
          state.pollingInterval = null;
          resetSearchButton();
          setSpinner(false);

          // Refresh data immediately
          fetchStats();
          fetchLeads();

          if (job.status === 'COMPLETED') {
            elements.progressAction.textContent = `Completed! Extracted ${job.processed} businesses.`;
          } else {
            elements.progressAction.textContent = `Job ended with error: ${job.error_message || 'Unknown'}`;
          }
        }
      } else if (res.status === 404) {
        // Job was cleared or not found - stop polling
        clearInterval(state.pollingInterval);
        state.pollingInterval = null;
        resetSearchButton();
        if (elements.progressPanel) {
          elements.progressPanel.classList.remove('active');
        }
      }
    } catch (err) {
      console.error('Error polling search job:', err);
    }
  }, 1200);
}

function updateProgressUI(job) {
  const pct = Math.min(100, Math.max(0, job.progress_pct || 0));
  elements.progressBarFill.style.width = `${pct}%`;
  elements.progressPct.textContent = `${Math.round(pct)}%`;
  elements.progressTotal.textContent = job.total_found || 0;
  elements.progressProcessed.textContent = job.processed || 0;
  elements.progressDuplicates.textContent = job.duplicates || 0;

  if (job.current_action) {
    elements.progressAction.textContent = job.current_action;
  }

  // Update logs terminal
  if (job.logs && job.logs.length) {
    elements.liveLogsTerminal.innerHTML = job.logs.map(log => `<div>${escapeHtml(log)}</div>`).join('');
    elements.liveLogsTerminal.scrollTop = elements.liveLogsTerminal.scrollHeight;
  }
}

function setSpinner(visible) {
  elements.progressPanel.querySelector('.progress-title .spinner').style.display = visible ? '' : 'none';
}

function resetSearchButton() {
  elements.btnSubmitSearch.disabled = false;
  elements.btnSubmitSearch.innerHTML = `<span>⚡</span> Launch Discovery Engine`;
}

// ==========================================================================
// Table Filtering & Rendering
// ==========================================================================
function applyFiltersAndRender() {
  let list = [...state.leads];

  // 1. Priority & Feature filter
  if (state.activeFilter === 'NO_WEBSITE') {
    list = list.filter(b => !b.website);
  } else if (state.activeFilter !== 'ALL') {
    list = list.filter(b => b.lead_score && b.lead_score.priority === state.activeFilter);
  }

  // Search form checkboxes
  if (elements.checkNoWebsite.checked) list = list.filter(b => !b.website);
  if (elements.checkPhone.checked) list = list.filter(b => b.phone);
  if (elements.checkEmail.checked) list = list.filter(b => b.email);

  // 2. Search query filter
  if (state.searchQuery) {
    const q = state.searchQuery;
    list = list.filter(b => 
      (b.name && b.name.toLowerCase().includes(q)) ||
      (b.category && b.category.toLowerCase().includes(q)) ||
      (b.address && b.address.toLowerCase().includes(q)) ||
      (b.phone && b.phone.includes(q))
    );
  }

  state.filteredLeads = list;
  renderTable();
}

function renderTable() {
  if (elements.tableCountLabel) {
    elements.tableCountLabel.textContent = `${state.filteredLeads.length} leads displayed`;
  }

  if (!state.filteredLeads.length) {
    elements.leadsTableBody.innerHTML = `
      <tr>
        <td colspan="8">
          <div class="empty-state">
            <div class="empty-state-icon">🔍</div>
            <h3>No leads found</h3>
            <p>Try launching a new search or adjusting your active filters.</p>
          </div>
        </td>
      </tr>
    `;
    return;
  }

  const rowsHtml = state.filteredLeads.map(b => {
    const ls = b.lead_score || { overall_score: 0, priority: 'LOW' };
    const priorityClass = `score-${ls.priority.toLowerCase()}`;
    const priorityIcon = ls.priority === 'HOT' ? '🔥' : (ls.priority === 'HIGH' ? '⚡' : '✨');

    // Website column
    let websiteHtml = '';
    if (b.website) {
      try {
        const domain = new URL(b.website).hostname.replace('www.', '');
        websiteHtml = `<a href="${escapeHtml(b.website)}" target="_blank" class="badge-website">🌐 ${escapeHtml(domain)}</a>`;
      } catch (e) {
        websiteHtml = `<span class="badge-website">🌐 Active</span>`;
      }
    } else {
      websiteHtml = `<span class="badge-nowebsite">🚨 No Website</span>`;
    }

    // Phone / WhatsApp
    const phoneHtml = b.phone 
      ? `<div style="display:flex;align-items:center;gap:6px;">
           <span style="font-weight:500;">${escapeHtml(b.phone)}</span>
         </div>`
      : `<span style="color:var(--text-muted);font-size:12px;">Not available</span>`;

    // Email
    const emailHtml = b.email
      ? `<span style="color:#a7f3d0;font-size:12px;display:flex;align-items:center;gap:4px;">✉️ ${escapeHtml(b.email)}</span>`
      : `<span style="color:var(--text-muted);font-size:12px;">—</span>`;

    // Socials icons
    let socialsHtml = '';
    if (b.social_profiles && b.social_profiles.length) {
      socialsHtml = b.social_profiles.map(sp => {
        let icon = '🔗';
        if (sp.platform === 'facebook') icon = '📘';
        if (sp.platform === 'instagram') icon = '📸';
        if (sp.platform === 'linkedin') icon = '💼';
        return `<a href="${escapeHtml(sp.url)}" target="_blank" title="${sp.platform}" class="icon-btn" style="width:24px;height:24px;font-size:12px;">${icon}</a>`;
      }).join(' ');
    } else {
      socialsHtml = `<span style="color:var(--text-muted);font-size:12px;">—</span>`;
    }

    return `
      <tr>
        <td>
          <div class="biz-name-cell">
            <span class="biz-name">${escapeHtml(b.name)}</span>
            <span class="biz-category">${escapeHtml(b.category || 'Local Business')} • ${escapeHtml(b.city || '')}</span>
          </div>
        </td>
        <td>${websiteHtml}</td>
        <td>${phoneHtml}</td>
        <td>
          <div class="rating-badge">
            ⭐ ${b.rating ? b.rating.toFixed(1) : '—'} 
            <span class="reviews-cnt">(${b.review_count || 0})</span>
          </div>
        </td>
        <td>${emailHtml}</td>
        <td><div style="display:flex;gap:4px;">${socialsHtml}</div></td>
        <td>
          <span class="score-badge ${priorityClass}">
            ${priorityIcon} ${ls.overall_score} ${ls.priority}
          </span>
        </td>
        <td>
          <div class="action-buttons">
            <button class="btn btn-secondary btn-sm" onclick="openLeadDrawer(${b.id})">
              Details
            </button>
            ${b.website ? `<button class="icon-btn" title="Enrich Website" onclick="enrichSingleLead(${b.id})">🕷️</button>` : ''}
          </div>
        </td>
      </tr>
    `;
  }).join('');

  elements.leadsTableBody.innerHTML = rowsHtml;
}

// ==========================================================================
// Lead Details Drawer (Section 27)
// ==========================================================================
window.openLeadDrawer = async function(businessId) {
  try {
    const res = await fetch(`${API_BASE}/businesses/${businessId}`);
    if (res.ok) {
      const biz = await res.json();
      state.selectedBusiness = biz;
      renderLeadDrawer(biz);
      elements.leadModal.classList.add('active');
    }
  } catch (err) {
    console.error('Error opening lead details:', err);
  }
};

function renderLeadDrawer(biz) {
  const ls = biz.lead_score || { overall_score: 0, priority: 'LOW', website_opportunity: 0, business_strength: 0, contactability_score: 0 };
  
  elements.drawerBizName.textContent = biz.name;
  elements.drawerCategory.textContent = `${biz.category || 'Business'} • ${biz.city || 'Local'}`;
  
  elements.drawerPriorityBadge.textContent = `${ls.priority === 'HOT' ? '🔥' : '⚡'} ${ls.priority}`;
  elements.drawerPriorityBadge.className = `score-badge score-${ls.priority.toLowerCase()}`;
  elements.drawerScoreOverall.textContent = `${ls.overall_score}/100`;

  elements.drawerWebsiteOpp.textContent = `${ls.website_opportunity}%`;
  elements.drawerBizStrength.textContent = `${ls.business_strength}%`;
  elements.drawerContactScore.textContent = `${ls.contactability_score}%`;

  // Score Reasons
  if (ls.score_reasons && ls.score_reasons.length) {
    elements.drawerReasonsList.innerHTML = ls.score_reasons.map(r => `<li>${escapeHtml(r)}</li>`).join('');
  } else {
    elements.drawerReasonsList.innerHTML = `<li>Standard local business metrics applied.</li>`;
  }

  // Pitch Angles
  if (ls.pitch_angles && ls.pitch_angles.length) {
    elements.drawerPitchesList.innerHTML = ls.pitch_angles.map(p => `<li><strong>Pitch:</strong> ${escapeHtml(p)}</li>`).join('');
  } else {
    elements.drawerPitchesList.innerHTML = `<li>Recommend local search SEO and modern lead-capture web presence.</li>`;
  }

  // Contacts
  elements.drawerPhone.textContent = biz.phone || 'None provided';
  elements.drawerEmail.textContent = biz.email || 'None discovered yet';
  elements.drawerWebsite.textContent = biz.website || 'No website registered';
  elements.drawerAddress.textContent = biz.address || 'Address not available';

  // Digital audit
  const web = biz.website_info;
  elements.drawerCms.textContent = web ? (web.detected_cms || 'Custom') : (biz.website ? 'Not analyzed yet' : 'None');
  elements.drawerSsl.textContent = web ? (web.has_ssl ? 'Active (HTTPS)' : 'Insecure (HTTP)') : (biz.website ? 'Pending' : 'N/A');

  // Socials
  if (biz.social_profiles && biz.social_profiles.length) {
    elements.drawerSocials.innerHTML = biz.social_profiles.map(sp => 
      `<a href="${escapeHtml(sp.url)}" target="_blank" class="badge-website">${sp.platform}: ${escapeHtml(sp.url.slice(0, 30))}...</a>`
    ).join(' ');
  } else {
    elements.drawerSocials.textContent = 'None detected';
  }

  // Google Maps button
  if (biz.google_maps_url) {
    elements.btnOpenMaps.href = biz.google_maps_url;
    elements.btnOpenMaps.style.display = 'inline-flex';
  } else {
    elements.btnOpenMaps.style.display = 'none';
  }

  // Enrich button state
  if (!biz.website) {
    elements.btnEnrichLead.disabled = true;
    elements.btnEnrichLead.textContent = 'No Website to Enrich';
  } else {
    elements.btnEnrichLead.disabled = false;
    elements.btnEnrichLead.textContent = '🕷️ Run Website Enrichment';
  }
}

function closeLeadDrawer() {
  elements.leadModal.classList.remove('active');
  state.selectedBusiness = null;
}

async function handleEnrichSelected() {
  if (!state.selectedBusiness) return;
  const bizId = state.selectedBusiness.id;

  elements.btnEnrichLead.disabled = true;
  elements.btnEnrichLead.textContent = 'Crawling Website...';

  try {
    const res = await fetch(`${API_BASE}/businesses/${bizId}/enrich`, { method: 'POST' });
    if (res.ok) {
      const updatedBiz = await res.json();
      state.selectedBusiness = updatedBiz;
      renderLeadDrawer(updatedBiz);
      fetchStats();
      fetchLeads();
      alert('Enrichment complete! Contacts and audit updated.');
    } else {
      const err = await res.json();
      alert(`Enrichment failed: ${err.detail || 'Could not crawl site'}`);
    }
  } catch (err) {
    console.error('Enrich error:', err);
    alert('Enrichment connection error');
  } finally {
    elements.btnEnrichLead.disabled = false;
    elements.btnEnrichLead.textContent = '🕷️ Run Website Enrichment';
  }
}

window.enrichSingleLead = async function(bizId) {
  try {
    const res = await fetch(`${API_BASE}/businesses/${bizId}/enrich`, { method: 'POST' });
    if (res.ok) {
      fetchStats();
      fetchLeads();
      alert('Lead successfully enriched with website data!');
    }
  } catch (e) {
    console.error(e);
  }
};

// ==========================================================================
// Exports (Section 28)
// ==========================================================================
async function triggerExport(format) {
  if (!state.filteredLeads.length) {
    alert('No leads available to export');
    return;
  }

  const payload = {
    format: format,
    business_ids: state.filteredLeads.map(b => b.id),
  };

  try {
    const res = await fetch(`${API_BASE}/export`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    if (res.ok) {
      const data = await res.json();
      // Download via window location
      window.location.href = data.download_url;

      // Offer convenient post-export data clearing
      setTimeout(() => {
        if (confirm(`Export generated successfully (${data.total_records} leads)!\n\nWould you like to clear these leads now to make room for new search entries?`)) {
          clearAllLeadsData(true);
        }
      }, 1500);
    } else {
      alert('Export failed. Please check criteria.');
    }
  } catch (err) {
    console.error('Export error:', err);
    alert('Failed to generate export file');
  }
}

// Utility: HTML escape
function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}
