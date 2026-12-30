const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const chooseVideo = document.getElementById('chooseVideo');
const linkInput = document.getElementById('linkInput');
const linkGo = document.getElementById('linkGo');
const analyzeBtn = document.getElementById('analyzeBtn');
const methodPanel = document.getElementById('methodPanel');
const resultsPanel = document.getElementById('resultsPanel');
const resultsGrid = document.getElementById('resultsGrid');
const selectedFile = document.getElementById('selectedFile');
const fileName = document.getElementById('fileName');
const fileMeta = document.getElementById('fileMeta');
const uploadStatus = document.getElementById('uploadStatus');
const fragmentCount = document.getElementById('fragmentCount');
const fragmentCountVal = document.getElementById('fragmentCountVal');
const fragmentLen = document.getElementById('fragmentLen');
const startAnalysis = document.getElementById('startAnalysis');
const resultNote = document.getElementById('resultNote');
const serverUpload = document.getElementById('serverUpload');

const API_BASE = (window.ANIMECUT_API_URL || '').replace(/\/$/, '');
let currentFile = null;
let currentUrl = null;
let currentMode = 'ai';
let currentJobId = null;
let results = [];

function apiUrl(path) { return API_BASE + path; }

chooseVideo.addEventListener('click', () => fileInput.click());
document.querySelectorAll('[data-open-upload]').forEach(btn => btn.addEventListener('click', () => fileInput.click()));
fileInput.addEventListener('change', e => setFile(e.target.files[0]));
dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('drag'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag'));
dropZone.addEventListener('drop', e => { e.preventDefault(); dropZone.classList.remove('drag'); setFile(e.dataTransfer.files[0]); });
linkGo.addEventListener('click', () => { currentUrl = linkInput.value.trim(); if (!currentUrl) return; currentFile = null; selectedFile.hidden = true; uploadStatus.textContent = 'Ссылка готова: ' + currentUrl; analyzeBtn.disabled = false; methodPanel.hidden = false; });
document.getElementById('clearFile').addEventListener('click', () => { currentFile = null; currentUrl = null; fileInput.value = ''; selectedFile.hidden = true; analyzeBtn.disabled = true; uploadStatus.textContent = 'Выберите видео, чтобы начать.' });
serverUpload.addEventListener('click', () => { fileInput.click(); });
fragmentCount.addEventListener('input', () => fragmentCountVal.textContent = fragmentCount.value);
document.querySelectorAll('[data-mode]').forEach(btn => btn.addEventListener('click', () => {
  currentMode = btn.dataset.mode;
  document.querySelectorAll('[data-mode]').forEach(b => {
    b.classList.remove('primary');
    b.classList.add('ghost');
  });
  btn.classList.remove('ghost');
  btn.classList.add('primary');
}));
analyzeBtn.addEventListener('click', () => {
  if (!(currentFile || currentUrl)) return;
  methodPanel.hidden = false;
  requestAnimationFrame(() => methodPanel.scrollIntoView({ behavior: 'smooth', block: 'start' }));
});
startAnalysis.addEventListener('click', async () => {
  startAnalysis.disabled = true; startAnalysis.textContent = 'Анализируем…'; resultsPanel.hidden = false; resultsGrid.innerHTML = '<div class="card"><p>AI сканирует видео: сцены, движение, звук и темп.</p></div>'; resultNote.textContent = 'Обработка может занять некоторое время.';
  try {
    const health = await fetch(apiUrl('/api/health')).then(r => r.ok ? r.json() : Promise.reject(new Error('health failed'))).catch(() => null);
    if (!health || !health.ok) throw new Error('AnimeCut API недоступен. Запустите server/app.py или проверьте адрес API.');
    if (!health.ffmpeg) throw new Error('На сервере не найден FFmpeg/FFprobe. Установите FFmpeg и перезапустите API.');
    let payload;
    if (currentFile) {
      const fd = new FormData(); fd.append('video', currentFile); fd.append('mode', currentMode); fd.append('count', fragmentCount.value); fd.append('duration', fragmentLen.value);
      const res = await fetch(apiUrl('/api/analyze'), { method:'POST', body:fd }); payload = await res.json();
    } else {
      const res = await fetch(apiUrl('/api/analyze-url'), { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({ url:currentUrl, mode:currentMode, count:Number(fragmentCount.value), duration:Number(fragmentLen.value) }) }); payload = await res.json();
    }
    if (!payload.ok) throw new Error(payload.error || 'Анализ не выполнен');
    if (!payload.fragments || payload.fragments.length === 0) throw new Error('Фрагменты не найдены');
    currentJobId = payload.job_id;
    results = payload.fragments; renderResults(); resultNote.textContent = 'Готово: ' + results.length + ' фрагментов.';
  } catch (err) {
    resultsGrid.innerHTML = ''; resultsPanel.hidden = true; resultNote.textContent = err.message || 'Анализ не выполнен. Проверьте, что сервер запущен и FFmpeg установлен.';
  } finally { startAnalysis.disabled = false; startAnalysis.textContent = 'Запустить анализ'; }
});

function setFile(file) { if (!file) return; if (!file.type.startsWith('video/') && !/\.(mp4|mov)$/i.test(file.name)) { uploadStatus.textContent = 'Нужен MP4 или MOV.'; return; } currentFile = file; currentUrl = null; fileName.textContent = file.name; fileMeta.textContent = formatBytes(file.size) + ' • ' + file.type; selectedFile.hidden = false; uploadStatus.textContent = 'Готово к анализу.'; analyzeBtn.disabled = false; methodPanel.hidden = false; }
function formatBytes(n){ if (n > 1024*1024*1024) return (n/1024*1024/1024).toFixed(2)+' GB'; if (n > 1024*1024) return (n/1024/1024).toFixed(1)+' MB'; return Math.round(n/1024)+' KB'; }
function fmt(sec){ sec=Math.max(0,Math.floor(sec)); const m=String(Math.floor(sec/60)).padStart(2,'0'), s=String(sec%60).padStart(2,'0'); return `${m}:${s}`; }
function renderResults(){ resultsGrid.innerHTML = results.map(r => `<article class="result-card"><div class="result-thumb"><div class="play"></div><span class="timecode">${fmt(r.start)} - ${fmt(r.end)}</span></div><div class="result-body"><div class="timecode">#${String(r.id).padStart(2,'0')} • ${r.score}% совпадения</div><div class="result-title">${escapeHtml(r.title)}</div><p style="color:var(--muted);font-size:14px;margin:8px 0 0">${escapeHtml(r.reason || '')}</p><div class="result-actions"><a class="ghost" href="#" data-preview="${r.id}">Просмотр</a><a class="pink" href="${apiUrl(`/api/download/${currentJobId}/${r.id}?format=mp4`)}">MP4</a><a class="subtle" href="${apiUrl(`/api/download/${currentJobId}/${r.id}?format=mp3`)}">MP3</a></div></div></article>`).join(''); resultsGrid.querySelectorAll('[data-preview]').forEach(a => a.addEventListener('click', e => { e.preventDefault(); openModal(results.find(x=>x.id===Number(a.dataset.preview))); })); }
function openModal(r){ if (!r) return; const modal = document.createElement('div'); modal.className = 'modal'; modal.innerHTML = `<div class="modal-card"><button class="modal-close">✕</button><div class="modal-video"><video controls src="${apiUrl(`/api/preview/${currentJobId}/${r.id}`)}"></video></div><div class="modal-meta"><b>${escapeHtml(r.title)}</b><span>${fmt(r.start)} - ${fmt(r.end)}</span></div></div>`; modal.addEventListener('click', e => { if (e.target === modal || e.target.classList.contains('modal-close')) modal.remove(); }); document.body.appendChild(modal); }
function escapeHtml(s){ return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
