/**
 * BeatForge — Frontend Application v2
 * Mix & Compare Studio
 */

const API = '';
let currentProjectId = null;
let generatedTracks = {}; // type -> {file, prompt}
let mixInitialized = false;
let trackDuration = 8; // Default duration from uploaded track
let drumSamples = {}; // category -> [{name, index}]
let hasCachedStems = false;

const $ = sel => document.querySelector(sel);
const $$ = sel => document.querySelectorAll(sel);

// ============================
// Toast
// ============================
function showToast(msg, type='info') {
    const t = document.createElement('div');
    t.className = `toast ${type}`;
    t.textContent = msg;
    $('#toastContainer').appendChild(t);
    setTimeout(() => { t.style.opacity='0'; setTimeout(()=>t.remove(),300); }, 4000);
}

function setStatus(text, state='ready') {
    $('#statusText').textContent = text;
    $('#statusDot').className = 'status-indicator' + (state==='processing'?' processing':'') + (state==='error'?' error':'');
}

// ============================
// Upload
// ============================
const uploadZone = $('#uploadZone');
const fileInput = $('#fileInput');

uploadZone.addEventListener('click', () => fileInput.click());
uploadZone.addEventListener('dragover', e => { e.preventDefault(); uploadZone.classList.add('dragover'); });
uploadZone.addEventListener('dragleave', () => uploadZone.classList.remove('dragover'));
uploadZone.addEventListener('drop', e => { e.preventDefault(); uploadZone.classList.remove('dragover'); if(e.dataTransfer.files.length) uploadFile(e.dataTransfer.files[0]); });
fileInput.addEventListener('change', () => { if(fileInput.files.length) uploadFile(fileInput.files[0]); });
$('#removeFile').addEventListener('click', () => { location.reload(); });

async function uploadFile(file) {
    setStatus('Uploading...', 'processing');
    const fd = new FormData();
    fd.append('file', file);
    try {
        const res = await fetch(`${API}/api/upload`, {method:'POST', body:fd});
        if(!res.ok) { const e = await res.json(); throw new Error(e.detail||'Upload failed'); }
        const data = await res.json();
        currentProjectId = data.project_id;
        trackDuration = data.duration || 8;
        uploadZone.style.display = 'none';
        $('#fileInfo').style.display = '';
        $('#fileName').textContent = data.filename;
        $('#fileMeta').textContent = `${data.duration.toFixed(1)}s · ${data.sample_rate}Hz`;
        $('#pipelineSection').style.display = '';
        resetSteps();
        setStatus('File loaded');
        showToast(`Loaded: ${data.filename}`, 'success');

        // Show cache button if cached stems exist
        if(data.has_cached_stems) {
            hasCachedStems = true;
            $('#cacheActions').style.display = '';
            const stemNames = data.cached_stems && data.cached_stems.stems
                ? Object.keys(data.cached_stems.stems).join(', ')
                : 'stems';
            $('#cacheInfo').textContent = `Found cached: ${stemNames}`;
        }
    } catch(err) {
        setStatus('Upload failed', 'error');
        showToast(err.message, 'error');
    }
}

// ============================
// Pipeline
// ============================
function resetSteps() {
    ['Separate','Analyze','Extract'].forEach(n => {
        $(`#step${n}`).classList.remove('active','completed');
        $(`#status${n}`).textContent = 'Pending';
    });
    $('#progressContainer').style.display = 'none';
}
function setStep(name, status) {
    const el = $(`#step${name}`);
    el.classList.remove('active','completed');
    if(status==='active') el.classList.add('active');
    if(status==='completed') el.classList.add('completed');
    $(`#status${name}`).textContent = status==='active'?'Processing...':status==='completed'?'Done':'Pending';
}
function showProgress(show=true) { $('#progressContainer').style.display = show?'':'none'; }
function updateProgress(pct, txt) { $('#progressFill').style.width = pct+'%'; $('#progressText').textContent = txt||`${Math.round(pct)}%`; }

$('#btnFullPipeline').addEventListener('click', runFullPipeline);
$('#btnSeparate').addEventListener('click', () => runStep('separate', 'Separate'));
$('#btnAnalyze').addEventListener('click', () => runStep('analyze', 'Analyze'));
$('#btnExtract').addEventListener('click', () => runStep('extract', 'Extract'));

// Cache loading
$('#btnLoadCache').addEventListener('click', async () => {
    if(!currentProjectId) return;
    setStatus('Loading cached stems...','processing');
    try {
        const res = await apiPost(`/api/project/${currentProjectId}/load-cached-stems`);
        setStatus('Cached stems loaded');
        showToast(`Loaded ${res.stems.length} cached stems`,'success');
        showStems(res.stems);
        showGenerator();
        if(res.bpm) $('#genBPM').value = Math.round(res.bpm);
        // Show results section with cached data
        $('#resultsSection').style.display = '';
        if(res.bpm) $('#resultBPM').textContent = Math.round(res.bpm);
        if(res.key) $('#resultKey').textContent = res.key;
        // Auto-run MIDI extraction
        setStep('Analyze','completed');
        runStep('extract', 'Extract');
    } catch(err) {
        setStatus('Cache load failed','error');
        showToast(err.message,'error');
    }
});

async function runFullPipeline() {
    if(!currentProjectId) return;
    resetSteps(); showProgress(true);

    try {
        setStep('Separate','active'); setStatus('Separating stems...','processing'); updateProgress(10,'Separating...');
        const sep = await apiPost(`/api/project/${currentProjectId}/separate`);
        setStep('Separate','completed'); updateProgress(35,'Separation done');
        showStems(sep.stems);

        setStep('Analyze','active'); setStatus('Analyzing...','processing'); updateProgress(45,'Analyzing...');
        const ana = await apiPost(`/api/project/${currentProjectId}/analyze`);
        setStep('Analyze','completed'); updateProgress(65,'Analysis done');
        showResults(ana);

        setStep('Extract','active'); setStatus('Extracting MIDI...','processing'); updateProgress(75,'Extracting...');
        await apiPost(`/api/project/${currentProjectId}/extract`);
        setStep('Extract','completed'); updateProgress(100,'Complete');

        setStatus('Pipeline complete');
        showToast('Pipeline completed! Now generate AI tracks.', 'success');
        showGenerator();
        if(ana.bpm) $('#genBPM').value = Math.round(ana.bpm);
        setTimeout(()=>showProgress(false), 2000);
    } catch(err) {
        setStatus('Pipeline failed','error');
        showToast(err.message,'error');
    }
}

async function runStep(step, displayName) {
    if(!currentProjectId) return;
    setStep(displayName,'active'); setStatus(`Running ${step}...`,'processing'); showProgress(true); updateProgress(50,`${step}...`);
    try {
        const res = await apiPost(`/api/project/${currentProjectId}/${step}`);
        setStep(displayName,'completed'); updateProgress(100,'Done'); setStatus(`${step} complete`);
        showToast(`${displayName} completed!`,'success');
        if(step==='separate') showStems(res.stems);
        if(step==='analyze') { showResults(res); showGenerator(); }
        if(step==='extract') {}
        setTimeout(()=>showProgress(false), 1500);
    } catch(err) {
        setStep(displayName,'error'); setStatus(`${step} failed`,'error'); showToast(err.message,'error');
    }
}

// ============================
// Results
// ============================
function showResults(data) {
    $('#resultsSection').style.display = '';
    if(data.bpm) $('#resultBPM').textContent = Math.round(data.bpm);
    if(data.key) $('#resultKey').textContent = data.key;
    if(data.analysis) {
        const k = Object.keys(data.analysis)[0];
        if(k) { const a = data.analysis[k]; if(a.scale) $('#resultScale').textContent = a.scale; if(a.chord_count) $('#resultChords').textContent = a.chord_count; }
    }
}

const STEM_COLORS = {drums:'#ff4444',bass:'#4488ff',vocals:'#ff44ff',guitar:'#44ff44',piano:'#ffff44',other:'#888'};

function showStems(stems) {
    $('#stemsSection').style.display = '';
    const grid = $('#stemsGrid');
    grid.innerHTML = '';
    stems.forEach(s => {
        const c = STEM_COLORS[s.name]||'#888';
        grid.innerHTML += `<div class="stem-card">
            <div class="stem-name"><span class="stem-dot" style="background:${c}"></span>${s.name.toUpperCase()}</div>
            <div class="stem-duration">${s.duration.toFixed(1)}s</div>
            <div class="stem-player"><audio controls preload="none" src="/api/project/${currentProjectId}/audio/${s.name}"></audio></div>
        </div>`;
    });
}

function showGenerator() {
    $('#generatorSection').style.display = '';
    $('#mixSection').style.display = '';
    $('#exportSection').style.display = '';
    // Set default duration to track length
    if(trackDuration > 0) $('#genDuration').value = Math.round(trackDuration);
    // Load drum samples
    loadDrumSamples();
}

async function loadDrumSamples() {
    try {
        const res = await fetch(`${API}/api/samples`);
        const data = await res.json();
        drumSamples = data.categories || {};
        buildSampleSelectors();
    } catch(err) {
        console.error('Failed to load samples:', err);
        $('#sampleSelectors').innerHTML = '<div style="font-size:12px;color:var(--red)">Failed to load samples. Check samples directory.</div>';
    }
}

const CATEGORY_LABELS = {
    kick: 'Kick', snare: 'Snare', hihat_c: 'Closed HH', hihat_o: 'Open HH',
    clap: 'Clap', cowbell: 'Cowbell', crash: 'Crash', perc: 'Percussion',
    rim: 'Rimshot', snap: 'Snap', bass_hit: 'Bass Hit', impact: 'Impact',
};

function buildSampleSelectors() {
    const container = $('#sampleSelectors');
    container.innerHTML = '';

    const categories = ['kick','snare','hihat_c','hihat_o','clap','cowbell','crash','perc','rim','snap'];

    categories.forEach(cat => {
        const samples = drumSamples[cat] || [];
        if(samples.length === 0) return;

        const div = document.createElement('div');
        div.className = 'form-group';
        div.style.minWidth = '130px';
        div.style.flex = '1 1 130px';

        const label = document.createElement('label');
        label.textContent = CATEGORY_LABELS[cat] || cat;
        div.appendChild(label);

        const select = document.createElement('select');
        select.id = `sample_${cat}`;
        select.style.width = '100%';
        samples.forEach((s, i) => {
            const opt = document.createElement('option');
            opt.value = i;
            opt.textContent = s.name;
            select.appendChild(opt);
        });
        div.appendChild(select);
        container.appendChild(div);
    });
}

// ============================
// Generation Mode Switch
// ============================
const genModeEl = $('#genMode');
const midiResynthOptions = $('#midiResynthOptions');
const musicgenOptions = $('#musicgenOptions');
const genModeHint = $('#genModeHint');
const genModeBadge = $('#genModeBadge');

const MODE_HINTS = {
    sample_drums: 'Uses real WAV drum samples from your collection + extracted MIDI patterns. Professional quality.',
    midi_resynthesis: 'Synthesized sounds from MIDI variation. Works for all track types.',
    musicgen: 'Creative AI generation: describes what you want in text, AI composes from scratch.',
};

const MODE_BADGES = {
    sample_drums: 'Sample Drums',
    midi_resynthesis: 'MIDI Re-Synth',
    musicgen: 'MusicGen',
};

if(genModeEl) {
    genModeEl.addEventListener('change', () => {
        const mode = genModeEl.value;
        const sampleDrumsOpts = $('#sampleDrumsOptions');
        if(sampleDrumsOpts) sampleDrumsOpts.style.display = mode === 'sample_drums' ? '' : 'none';
        if(midiResynthOptions) midiResynthOptions.style.display = mode === 'midi_resynthesis' ? '' : 'none';
        if(musicgenOptions) musicgenOptions.style.display = mode === 'musicgen' ? '' : 'none';
        const promptSection = $('#promptSection');
        if(promptSection) promptSection.style.display = mode === 'musicgen' ? '' : 'none';
        if(genModeHint) genModeHint.textContent = MODE_HINTS[mode] || '';
        if(genModeBadge) genModeBadge.textContent = MODE_BADGES[mode] || '';
    });
}

// Sample variation strength slider
const sampleVariation = $('#sampleVariation');
const sampleVariationLabel = $('#sampleVariationLabel');
if(sampleVariation) {
    sampleVariation.addEventListener('input', () => {
        const val = sampleVariation.value;
        let label = `${val}%`;
        if(val < 20) label += ' -- Conservative';
        else if(val < 40) label += ' -- Subtle';
        else if(val < 60) label += ' -- Balanced';
        else label += ' -- Creative';
        if(sampleVariationLabel) sampleVariationLabel.textContent = label;
    });
}

// Variation strength slider
const genVariation = $('#genVariation');
const genVariationLabel = $('#genVariationLabel');
if(genVariation) {
    genVariation.addEventListener('input', () => {
        const val = genVariation.value;
        let label = `${val}%`;
        if(val < 25) label += ' -- Conservative';
        else if(val < 50) label += ' -- Subtle';
        else if(val < 75) label += ' -- Balanced';
        else label += ' -- Creative';
        if(genVariationLabel) genVariationLabel.textContent = label;
    });
}

// ============================
// Prompt Generator
// ============================
$('#btnGenPrompt').addEventListener('click', async () => {
    if(!currentProjectId) return;
    const type = $('#genType').value;
    const style = $('#genStyle').value;
    const hint = $('#genPrompt').value;

    setStatus('Generating prompt...','processing');
    try {
        const params = new URLSearchParams({track_type:type, style, custom_hint:hint});
        const res = await fetch(`${API}/api/project/${currentProjectId}/generate-prompt?${params}`, {method:'POST'});
        const data = await res.json();

        $('#genPrompt').value = data.prompt;
        $('#promptDetails').style.display = '';
        $('#promptNegative').textContent = data.negative_hint || 'None';
        $('#promptRationale').textContent = data.rationale || '';
        setStatus('Prompt generated');
        showToast('Detailed prompt generated!','success');
    } catch(err) {
        setStatus('Prompt generation failed','error');
        showToast(err.message,'error');
    }
});

// ============================
// AI Generation
// ============================
$('#btnGenerate').addEventListener('click', async () => {
    if(!currentProjectId) return;
    const btn = $('#btnGenerate');
    const duration = parseFloat($('#genDuration').value) || trackDuration || 8;
    const mode = $('#genMode') ? $('#genMode').value : 'sample_drums';

    btn.disabled = true;
    const modeLabels = {sample_drums: 'Sampling', midi_resynthesis: 'Re-synthesizing', musicgen: 'AI generating'};
    const modeLabel = modeLabels[mode] || 'Generating';
    btn.textContent = `${modeLabel}...`;
    setStatus(`${modeLabel}...`,'processing');

    try {
        let res;
        let strategyLabel;

        if(mode === 'sample_drums') {
            // Sample-based drum generation
            const params = new URLSearchParams({
                gen_type: $('#genType').value,
                bpm: $('#genBPM').value,
                variation_strength: String(($('#sampleVariation') ? parseInt($('#sampleVariation').value) : 30) / 100),
            });
            // Add sample selections
            ['kick','snare','hihat_c','hihat_o','clap','cowbell','crash','perc','rim','snap'].forEach(cat => {
                const sel = $(`#sample_${cat}`);
                if(sel) params.set(`${cat}_sample`, sel.value);
            });
            res = await apiPost(`/api/project/${currentProjectId}/generate-with-samples?${params}`);
            strategyLabel = 'Sample Drums';

        } else if(mode === 'midi_resynthesis') {
            const params = new URLSearchParams({
                gen_type: $('#genType').value,
                style: $('#genStyle').value,
                bpm: $('#genBPM').value,
                duration: String(duration),
                prompt: $('#genPrompt').value,
                gen_mode: mode,
                preset_name: $('#genPreset') ? $('#genPreset').value : '',
                variation_strength: String(($('#genVariation') ? parseInt($('#genVariation').value) : 50) / 100),
            });
            res = await apiPost(`/api/project/${currentProjectId}/generate?${params}`);
            strategyLabel = `MIDI Re-Synth (${res.synth_backend || 'synth'})`;

        } else {
            // MusicGen
            const params = new URLSearchParams({
                gen_type: $('#genType').value,
                style: $('#genStyle').value,
                bpm: $('#genBPM').value,
                duration: String(duration),
                prompt: $('#genPrompt').value,
                gen_mode: 'musicgen',
                use_reference: ($('#genUseReference') ? $('#genUseReference').checked : false) ? 'true' : 'false',
            });
            res = await apiPost(`/api/project/${currentProjectId}/generate?${params}`);
            strategyLabel = `MusicGen (${res.backend || 'procedural'})`;
        }

        setStatus(`Generation complete: ${strategyLabel}`);
        showToast(`Generated ${res.type} via ${strategyLabel}`,'success');

        generatedTracks[res.type] = {file: res.file, prompt: res.prompt || ''};

        const item = document.createElement('div');
        item.className = 'generated-item';
        item.id = `gen_${res.type}`;
        const filename = res.file || '';
        item.innerHTML = `
            <span class="item-type">${res.type.toUpperCase()}</span>
            <span class="item-prompt" style="flex:0 0 auto">${strategyLabel}</span>
            <span style="font-size:11px;color:var(--text-muted);white-space:nowrap">${duration}s</span>
            ${filename ? `<audio controls preload="none" src="/api/project/${currentProjectId}/audio/generated/${filename}"></audio>` : ''}
        `;
        const list = $('#generatedList');
        const existing = $(`#gen_${res.type}`);
        if(existing) existing.replaceWith(item); else list.prepend(item);

        if(mixInitialized) updateMixerTrack(res.type, true);

    } catch(err) {
        setStatus('Generation failed','error');
        showToast(err.message,'error');
    } finally {
        btn.disabled = false; btn.textContent = 'Generate Audio';
    }
});

// ============================
// MIX STUDIO
// ============================
// Initialize mix when section becomes visible
const mixObserver = new MutationObserver(() => {
    if($('#mixSection').style.display !== 'none' && !mixInitialized) initMix();
});
mixObserver.observe($('#mixSection'), {attributes:true, attributeFilter:['style']});

async function initMix() {
    if(!currentProjectId || mixInitialized) return;
    try {
        await apiPost(`/api/project/${currentProjectId}/mix/init`);
        mixInitialized = true;
        buildMixerUI();
        loadPresets();
    } catch(err) {
        console.error('Mix init failed:', err);
    }
}

function buildMixerUI() {
    const grid = $('#mixerGrid');
    grid.innerHTML = '';

    const trackTypes = ['drums','bass','vocals','melody','chords'];
    // Only show tracks that exist as stems or generated
    const availableTracks = [];

    // Check which stems exist
    trackTypes.forEach(type => {
        const hasOriginal = true; // We'll check from project data
        const hasGenerated = generatedTracks[type] !== undefined;
        availableTracks.push({type, hasOriginal, hasGenerated});
    });

    availableTracks.forEach(({type, hasOriginal, hasGenerated}) => {
        const color = STEM_COLORS[type] || '#888';
        const track = document.createElement('div');
        track.className = 'mixer-track active-original';
        track.id = `mixer_${type}`;
        track.innerHTML = `
            <div class="track-label">
                <span class="track-dot" style="background:${color}"></span>
                ${type.toUpperCase()}
            </div>
            <div class="track-toggle">
                <button class="active" data-source="original" onclick="setTrackSource('${type}','original',this)">Original</button>
                <button ${hasGenerated?'':'disabled'} data-source="generated" onclick="setTrackSource('${type}','generated',this)">AI Generated</button>
            </div>
            <div class="track-volume">
                <input type="range" min="0" max="100" value="80" oninput="setTrackVolume('${type}',this.value)">
                <span class="track-volume-label">80%</span>
            </div>
            <button class="track-mute" onclick="toggleMute('${type}',this)">M</button>
            <button class="track-preview" onclick="previewTrack('${type}','original')">Original</button>
            ${hasGenerated ? `<button class="track-preview" onclick="previewTrack('${type}','generated')">AI</button>` : ''}
        `;
        grid.appendChild(track);
    });
}

function updateMixerTrack(type, hasGenerated) {
    const track = $(`#mixer_${type}`);
    if(!track) return;
    const genBtn = track.querySelector('button[data-source="generated"]');
    if(genBtn) genBtn.disabled = !hasGenerated;
    // Add preview button if not exists
    if(hasGenerated && !track.querySelector('.track-preview:last-of-type')) {
        const preview = document.createElement('button');
        preview.className = 'track-preview';
        preview.textContent = 'AI';
        preview.onclick = () => previewTrack(type, 'generated');
        track.appendChild(preview);
    }
}

async function setTrackSource(type, source, btn) {
    const track = $(`#mixer_${type}`);
    track.querySelectorAll('.track-toggle button').forEach(b => b.classList.remove('active','active-gen'));
    btn.classList.add(source==='generated'?'active-gen':'active');
    track.className = `mixer-track active-${source}`;

    try {
        await apiPost(`/api/project/${currentProjectId}/mix/set-source?track_name=${type}&source=${source}`);
    } catch(err) {
        showToast(err.message, 'error');
    }
}

async function setTrackVolume(type, val) {
    const track = $(`#mixer_${type}`);
    track.querySelector('.track-volume-label').textContent = val+'%';
    try {
        await apiPost(`/api/project/${currentProjectId}/mix/set-volume?track_name=${type}&volume=${val/100}`);
    } catch(err) {}
}

async function toggleMute(type, btn) {
    btn.classList.toggle('muted');
    const muted = btn.classList.contains('muted');
    btn.textContent = muted ? 'U' : 'M';
    try {
        await apiPost(`/api/project/${currentProjectId}/mix/set-mute?track_name=${type}&muted=${muted}`);
    } catch(err) {}
}

function previewTrack(type, source) {
    // Quick preview: play just this track
    let url;
    if(source === 'original') {
        url = `/api/project/${currentProjectId}/audio/${type}`;
    } else {
        const info = generatedTracks[type];
        if(info && info.file) {
            const filename = info.file.split('/').pop();
            url = `/api/project/${currentProjectId}/audio/generated/${filename}`;
        }
    }
    if(url) {
        const audio = new Audio(url);
        audio.play();
        showToast(`Playing ${source} ${type}`, 'info');
    }
}

// ============================
// Presets
// ============================
async function loadPresets() {
    if(!currentProjectId) return;
    try {
        const res = await fetch(`${API}/api/project/${currentProjectId}/mix/presets`);
        const data = await res.json();
        const container = $('#presetButtons');
        container.innerHTML = '';
        data.presets.forEach((p, i) => {
            const btn = document.createElement('button');
            btn.className = 'preset-btn';
            btn.innerHTML = `<span class="preset-name">${p.name}</span><span class="preset-desc">${p.description}</span>`;
            btn.onclick = () => renderPreset(i, p.name);
            container.appendChild(btn);
        });
    } catch(err) {
        console.error('Load presets failed:', err);
    }
}

async function renderPreset(index, name) {
    setStatus(`Rendering: ${name}...`, 'processing');
    try {
        const res = await apiPost(`/api/project/${currentProjectId}/mix/render-preset?preset_index=${index}`);
        setStatus('Preset rendered');
        showToast(`Rendered: ${name}`, 'success');

        // Add player
        const container = $('#presetPlayers');
        const item = document.createElement('div');
        item.className = 'preset-player-item';
        item.innerHTML = `
            <div class="preset-label">
                <strong>${name}</strong>
                <span>${res.description||''}</span>
            </div>
            <audio controls preload="none" src="/api/project/${currentProjectId}/mix/audio/${res.filename}"></audio>
        `;
        container.prepend(item);
    } catch(err) {
        setStatus('Render failed','error');
        showToast(err.message,'error');
    }
}

// Render current mix
$('#btnRenderMix').addEventListener('click', async () => {
    if(!currentProjectId) return;
    setStatus('Rendering mix...','processing');
    try {
        const res = await apiPost(`/api/project/${currentProjectId}/mix/render`);
        setStatus('Mix rendered');
        showToast('Mix rendered!','success');

        const player = $('#mixPlayer');
        player.style.display = '';
        $('#mixPlayerLabel').textContent = 'Current Mix';
        $('#mixAudio').src = `/api/project/${currentProjectId}/mix/audio/${res.filename}`;
    } catch(err) {
        setStatus('Render failed','error');
        showToast(err.message,'error');
    }
});

// Render all presets
$('#btnRenderAllPresets').addEventListener('click', async () => {
    if(!currentProjectId) return;
    setStatus('Rendering all presets...','processing');
    try {
        const presetsRes = await fetch(`${API}/api/project/${currentProjectId}/mix/presets`);
        const presetsData = await presetsRes.json();
        const container = $('#presetPlayers');
        container.innerHTML = '';

        for(let i=0; i<presetsData.presets.length; i++) {
            const p = presetsData.presets[i];
            try {
                const res = await apiPost(`/api/project/${currentProjectId}/mix/render-preset?preset_index=${i}`);
                const item = document.createElement('div');
                item.className = 'preset-player-item';
                item.innerHTML = `
                    <div class="preset-label"><strong>${p.name}</strong><span>${p.description}</span></div>
                    <audio controls preload="none" src="/api/project/${currentProjectId}/mix/audio/${res.filename}"></audio>
                `;
                container.appendChild(item);
            } catch(e) { console.warn(`Preset ${i} failed:`, e); }
        }
        setStatus('All presets rendered');
        showToast('All presets rendered! Compare them below.','success');
    } catch(err) {
        setStatus('Render failed','error');
        showToast(err.message,'error');
    }
});

// ============================
// Export
// ============================
$('#btnExport').addEventListener('click', async () => {
    if(!currentProjectId) return;
    $('#btnExport').disabled = true; $('#btnExport').textContent = 'Exporting...';
    setStatus('Exporting...','processing');
    try {
        const res = await apiPost(`/api/project/${currentProjectId}/export`);
        setStatus('Export complete');
        showToast('Project exported!','success');
        if(res.files && res.files.length) {
            $('#exportFiles').style.display = '';
            $('#exportFiles').innerHTML = res.files.map(f=>`<div class="export-file">${f}</div>`).join('');
        }
    } catch(err) {
        setStatus('Export failed','error');
        showToast(err.message,'error');
    } finally {
        $('#btnExport').disabled = false; $('#btnExport').textContent = 'Export Project';
    }
});

// ============================
// API Helper
// ============================
async function apiPost(url) {
    const res = await fetch(`${API}${url}`, {method:'POST'});
    if(!res.ok) { const e = await res.json().catch(()=>({detail:'Request failed'})); throw new Error(e.detail||'Request failed'); }
    return res.json();
}

console.log('BeatForge v2 loaded');
