const splashEl = document.getElementById('splash-screen');
if (splashEl) {
    setTimeout(() => {
        splashEl.classList.add('fade-out');
        splashEl.style.display = 'none';
    }, 1400);
}

const themeSelect = document.getElementById('theme-select');
let savedTheme = localStorage.getItem('dhruvin_theme') || 'theme-rainbow';
if (savedTheme === 'theme-white') {
    savedTheme = 'theme-rainbow';
    localStorage.setItem('dhruvin_theme', 'theme-rainbow');
}
document.body.style.background = '';
document.body.className = savedTheme;
if (themeSelect) {
    themeSelect.value = savedTheme;
    themeSelect.addEventListener('change', () => {
        document.body.className = themeSelect.value;
        localStorage.setItem('dhruvin_theme', themeSelect.value);
    });
}

const authScreen = document.getElementById('auth-screen');
const mainApp = document.getElementById('main-app');
const loggedUserLabel = document.getElementById('logged-user-label');
const logoutBtn = document.getElementById('logout-btn');
const historyList = document.getElementById('history-list');

const chatForm = document.getElementById('chat-form');
const userInput = document.getElementById('user-input');
const chatMessages = document.getElementById('chat-messages');
const newChatBtn = document.getElementById('new-chat-btn');
const voiceBtn = document.getElementById('voice-btn');
const ttsToggleBtn = document.getElementById('tts-toggle-btn');
const languageSelect = document.getElementById('language-select');
const engineSelect = document.getElementById('engine-select');

const lensBtn = document.getElementById('lens-btn');
const lensFileInput = document.getElementById('lens-file-input');
const lensPreviewBar = document.getElementById('lens-preview-bar');
const lensPreviewImg = document.getElementById('lens-preview-img');
const lensClearBtn = document.getElementById('lens-clear-btn');

const dhruvinView = document.getElementById('dhruvin-view');
const externalView = document.getElementById('external-view');
const moviesView = document.getElementById('movies-view');

let activeUserKey = '';
let selectedLensImage = null;
let isVoiceReplyEnabled = true;
let currentSessionId = 'chat_' + Date.now();
let cameraStream = null;
let scannerFacingMode = 'environment';
let liveScanInterval = null;
let isLiveScanning = false;
let isHandsFreeCallActive = false;
let activeFriendRoom = 'DHRUVIN-SQUAD';
let friendPollTimer = null;
let lastFriendMsgCount = 0;
let dhruvinMap = null;
let dhruvinMapMarker = null;

window.showAppForUser = function(username, userKey) {
    activeUserKey = userKey;
    if (authScreen) authScreen.classList.add('hidden');
    if (mainApp) mainApp.classList.remove('hidden');
    if (loggedUserLabel) loggedUserLabel.textContent = '👤 ' + username + ' (' + userKey + ')';
    loadSavedSessions();
};

function showLoginScreen() {
    activeUserKey = '';
    if (mainApp) mainApp.classList.add('hidden');
    if (authScreen) authScreen.classList.remove('hidden');
}

fetch('/api/status')
    .then(res => res.json())
    .then(data => { if (data.logged_in) window.showAppForUser(data.username, data.user_key); })
    .catch(() => {});

if (logoutBtn) {
    logoutBtn.addEventListener('click', async () => {
        if ('speechSynthesis' in window) window.speechSynthesis.cancel();
        await fetch('/api/logout', { method: 'POST' });
        showLoginScreen();
    });
}

function hideAllViews() {
    if (dhruvinView) dhruvinView.classList.add('hidden');
    if (externalView) externalView.classList.add('hidden');
    if (moviesView) moviesView.classList.add('hidden');
    const offView = document.getElementById('offline-view');
    if (offView) offView.classList.add('hidden');
    const frView = document.getElementById('friends-view');
    if (frView) frView.classList.add('hidden');
    const mapView = document.getElementById('map-view');
    if (mapView) mapView.classList.add('hidden');
    stopFriendPolling();
}

async function loadSavedSessions() {
    if (!activeUserKey || !historyList) return;
    try {
        const res = await fetch('/api/history?user_key=' + encodeURIComponent(activeUserKey));
        if (!res.ok) return;
        const data = await res.json();
        historyList.innerHTML = '';
        const list = data.sessions || new Array();
        list.forEach(s => {
            const item = document.createElement('div');
            item.className = 'history-item' + (s.session_id === currentSessionId ? ' active' : '');
            item.style.cssText = 'display:flex;justify-content:space-between;align-items:center;gap:6px;';

            const titleSpan = document.createElement('span');
            titleSpan.textContent = s.title;
            titleSpan.title = s.title;
            titleSpan.style.cssText = 'overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1;';

            const delBtn = document.createElement('button');
            delBtn.type = 'button';
            delBtn.textContent = '🗑️';
            delBtn.title = 'Delete this chat';
            delBtn.style.cssText = 'background:transparent;border:none;color:#ff6b6b;cursor:pointer;font-size:0.85rem;padding:2px 4px;border-radius:6px;flex-shrink:0;';
            delBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                deleteSavedSession(s.session_id);
            });

            item.appendChild(titleSpan);
            item.appendChild(delBtn);
            item.addEventListener('click', () => { openSavedSession(s.session_id); const sb = document.querySelector('.sidebar'); if (sb) sb.classList.remove('open'); });
            historyList.appendChild(item);
        });
    } catch (e) {}
}

async function deleteSavedSession(sessionId) {
    if (!confirm('Delete this chat permanently?')) return;
    try {
        const res = await fetch('/api/history/' + encodeURIComponent(sessionId) + '?user_key=' + encodeURIComponent(activeUserKey), {
            method: 'DELETE'
        });
        if (!res.ok) return;
        if (sessionId === currentSessionId) {
            currentSessionId = 'chat_' + Date.now();
            chatMessages.innerHTML = '<div class="message bot-message">Chat deleted. Start a new conversation!</div>';
        }
        loadSavedSessions();
    } catch (e) {}
}

async function openSavedSession(sessionId) {
    currentSessionId = sessionId;
    if (engineSelect) engineSelect.value = 'dhruvin';
    hideAllViews();
    if (dhruvinView) dhruvinView.classList.remove('hidden');
    loadSavedSessions();
    try {
        const res = await fetch('/api/history/' + encodeURIComponent(sessionId) + '?user_key=' + encodeURIComponent(activeUserKey));
        if (!res.ok) return;
        const data = await res.json();
        chatMessages.innerHTML = '';
        const msgs = data.messages || new Array();
        msgs.forEach(m => {
            const bubble = appendMessage(m.message, m.sender === 'user');
            if (m.video && m.video.id) attachVideoCard(bubble, m.video.id, m.video.title);
        });
    } catch (e) {}
}

if (newChatBtn) {
    newChatBtn.addEventListener('click', () => {
        currentSessionId = 'chat_' + Date.now();
        if (engineSelect) engineSelect.value = 'dhruvin';
        hideAllViews();
        if (dhruvinView) dhruvinView.classList.remove('hidden');
        chatMessages.innerHTML = '<div class="message bot-message">New chat started! How can I help you?</div>'; const sb = document.querySelector('.sidebar'); if (sb) sb.classList.remove('open');
        loadSavedSessions();
    });
}

if (engineSelect) {
    engineSelect.addEventListener('change', () => {
        const choice = engineSelect.value;
        hideAllViews();
        if (choice === 'dhruvin') { if (dhruvinView) dhruvinView.classList.remove('hidden'); return; }
        if (choice === 'live_map') {
            const mapView = document.getElementById('map-view');
            if (mapView) mapView.classList.remove('hidden');
            initDhruvinMap();
            return;
        }
        if (choice === 'friends_chat') {
            const frView = document.getElementById('friends-view');
            if (frView) frView.classList.remove('hidden');
            loadSavedContacts();
            joinFriendRoom();
            return;
        }
        if (choice === 'offline_kit') {
            const offView = document.getElementById('offline-view');
            if (offView) offView.classList.remove('hidden');
            renderOfflineNotes();
            return;
        }
        if (choice === 'inapp_movies') {
            if (moviesView) moviesView.classList.remove('hidden');
            return;
        }
        if (choice === 'google_web') {
            if (externalView) externalView.classList.remove('hidden');
            return;
        }
        if (choice === 'chatgpt_open') {
            engineSelect.value = 'dhruvin';
            if (dhruvinView) dhruvinView.classList.remove('hidden');
            window.open('https://chatgpt.com', '_blank', 'noopener,noreferrer');
        }
    });
}

const backToChatBtn = document.getElementById('back-to-chat-btn');
if (backToChatBtn) {
    backToChatBtn.addEventListener('click', () => {
        if (engineSelect) engineSelect.value = 'dhruvin';
        hideAllViews();
        if (dhruvinView) dhruvinView.classList.remove('hidden');
    });
}

function playInAppMovie(title, mp4Url) {
    const titleEl = document.getElementById('inapp-movie-title');
    const player = document.getElementById('inapp-movie-player');
    const source = document.getElementById('inapp-movie-source');
    if (titleEl) titleEl.textContent = 'Now Playing: ' + title;
    if (source && player) { source.src = mp4Url; player.load(); player.play(); }
}

const inappSearchForm = document.getElementById('inapp-search-form');
if (inappSearchForm) {
    inappSearchForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const q = document.getElementById('inapp-search-input').value.trim();
        const box = document.getElementById('inapp-search-results');
        if (!q) return;
        box.innerHTML = '<div style="color:#5f6368;text-align:center;">Searching...</div>';
        try {
            const res = await fetch('/api/web-search', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ query: q })
            });
            const data = await res.json();
            box.innerHTML = '';
            const results = data.results || new Array();
            results.forEach(r => {
                const item = document.createElement('a');
                item.href = r.url; item.target = '_blank'; item.rel = 'noopener noreferrer';
                item.style.cssText = 'text-decoration:none;display:block;padding:12px 14px;border-radius:12px;border:1px solid #e8eaed;background:#f8f9fa;';
                item.innerHTML = '<div style="color:#1a0dab;font-size:1.05rem;font-weight:600;">' + r.title + '</div><div style="color:#4d5156;font-size:0.88rem;">' + r.snippet + '</div>';
                box.appendChild(item);
            });
        } catch (err) { box.innerHTML = 'Search error: ' + err.message; }
    });
}

function getSelectedLanguage() {
    if (!languageSelect) return { langName: 'English', langCode: 'en-US' };
    const parts = languageSelect.value.split('|');
    return { langName: parts.at(0), langCode: parts.at(1) };
}

const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null;
if (SpeechRecognition && voiceBtn) {
    recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.onstart = () => voiceBtn.classList.add('listening');
    recognition.onend = () => voiceBtn.classList.remove('listening');
recognition.onresult = (event) => {
userInput.value = event.results.item(0).item(0).transcript;
chatForm.dispatchEvent(new Event('submit'));
};
voiceBtn.addEventListener('click', () => {
recognition.lang = getSelectedLanguage().langCode;
recognition.start();
});
} else if (voiceBtn) {
voiceBtn.style.display = 'none';
}
if (ttsToggleBtn) {
ttsToggleBtn.addEventListener('click', () => {
isVoiceReplyEnabled = !isVoiceReplyEnabled;
ttsToggleBtn.textContent = isVoiceReplyEnabled ? '🔊 Voice On' : '🔇 Voice Off';
if (!isVoiceReplyEnabled && 'speechSynthesis' in window) window.speechSynthesis.cancel();
});
}
function speakText(text) {
if (!isVoiceReplyEnabled || !('speechSynthesis' in window)) return;
window.speechSynthesis.cancel();
const u = new SpeechSynthesisUtterance(text);
u.lang = getSelectedLanguage().langCode;
u.onend = () => {
if (isHandsFreeCallActive && recognition) {
setTimeout(() => { try { recognition.lang = getSelectedLanguage().langCode; recognition.start(); } catch (e) {} }, 400);
}
};
window.speechSynthesis.speak(u);
}
function toggleHandsFreeCall() {
const btn = document.getElementById('call-mode-btn');
if (!recognition) { alert('Voice recognition not supported in this browser.'); return; }
isHandsFreeCallActive = !isHandsFreeCallActive;
if (isHandsFreeCallActive) {
isVoiceReplyEnabled = true;
if (ttsToggleBtn) ttsToggleBtn.textContent = '🔊 Voice On';
btn.textContent = '🔴 End Call';
btn.style.background = '#dc2626';
recognition.lang = getSelectedLanguage().langCode;
recognition.start();
} else {
btn.textContent = '📞 Talk Live';
btn.style.background = 'rgba(16,185,129,0.25)';
if ('speechSynthesis' in window) window.speechSynthesis.cancel();
try { recognition.stop(); } catch (e) {}
}
}
function appendMessage(text, isUser) {
const div = document.createElement('div');
div.className = 'message ' + (isUser ? 'user-message' : 'bot-message');
div.textContent = text;
chatMessages.appendChild(div);
chatMessages.scrollTop = chatMessages.scrollHeight;
return div;
}
function openYouTubeVideoPlayer(videoId, videoTitle) {
    const watchUrl = 'https://' + 'https://youtube.com' + encodeURIComponent(videoId);
    const isLocal = location.hostname === '127.0.0.1' || location.hostname === 'localhost';
    if (isLocal) {
        fetch('/api/open-video', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ video_id: videoId, title: videoTitle })
        }).catch(() => window.open(watchUrl, '_blank'));
    } else {
        window.open(watchUrl, '_blank', 'noopener,noreferrer');
    }
}

function attachVideoCard(parentBubble, videoId, videoTitle, searchQuery) {
    const card = document.createElement('div');
    card.className = 'video-card';
    card.style.cssText = 'margin-top:12px;border-radius:14px;overflow:hidden;background:rgba(10,14,24,0.85);border:1px solid rgba(138,180,248,0.35);max-width:350px;cursor:pointer;';

    if (videoId) {
        const thumbUrl = 'https://' + 'https://ytimg.com' + encodeURIComponent(videoId) + '/hqdefault.jpg';
        card.innerHTML =
            '<div style="position:relative;width:100%;height:190px;background:#000;overflow:hidden;">' +
            '<img src="' + thumbUrl + '" alt="Video Thumbnail" style="width:100%;height:100%;object-fit:cover;display:block;opacity:0.9;">' +
            '<div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;background:rgba(0,0,0,0.28);">' +
            '<div style="width:58px;height:40px;background:#ff0000;border-radius:12px;display:flex;align-items:center;justify-content:center;color:#fff;font-size:1.3rem;box-shadow:0 4px 18px rgba(0,0,0,0.6);">▶</div>' +
            '</div></div>' +
            '<div class="video-card-title" style="display:flex;justify-content:space-between;align-items:center;padding:10px 12px;gap:8px;">' +
            '<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:600;color:#8ab4f8;">' + (videoTitle || 'Related Video') + '</span>' +
            '<span style="background:#ff0000;color:#fff;padding:4px 10px;border-radius:8px;font-size:0.78rem;font-weight:700;flex-shrink:0;">▶ Watch</span>' +
            '</div>';
        card.onclick = () => openYouTubeVideoPlayer(videoId, videoTitle);
    } else {
        const q = encodeURIComponent(searchQuery || videoTitle || 'YouTube');
        const searchUrl = 'https://' + 'https://youtube.com' + q;
        card.innerHTML =
            '<a href="' + searchUrl + '" target="_blank" rel="noopener noreferrer" style="display:flex;align-items:center;gap:12px;padding:12px 14px;text-decoration:none;color:#fff;background:rgba(255,0,0,0.22);">' +
            '<div style="width:42px;height:30px;background:#ff0000;border-radius:8px;display:flex;align-items:center;justify-content:center;font-weight:700;flex-shrink:0;">▶</div>' +
            '<div style="font-size:0.88rem;font-weight:600;color:#8ab4f8;">' + (videoTitle || 'Watch on YouTube') + '</div>' +
            '</a>';
    }
    parentBubble.appendChild(card);
    if (chatMessages) chatMessages.scrollTop = chatMessages.scrollHeight;
}

function attachGeneratedImage(parentBubble, imgSrc) {
if (!imgSrc) return;
const wrap = document.createElement('div');
wrap.style.marginTop = '10px';
const img = document.createElement('img');
img.src = imgSrc + (imgSrc.startsWith('/') ? ('?t=' + Date.now()) : '');
img.style.cssText = 'width:280px;max-width:100%;border-radius:14px;display:block;border:2px solid #00f2fe;';
const link = document.createElement('a');
link.href = imgSrc; link.download = 'dhruvin-ai-image.jpg'; link.textContent = '⬇ Download Image';
link.style.cssText = 'display:inline-block;margin-top:8px;padding:6px 14px;border-radius:12px;background:rgba(0,210,255,0.25);color:#00f2fe;text-decoration:none;font-size:0.84rem;font-weight:600;';
wrap.appendChild(img); wrap.appendChild(link);
parentBubble.appendChild(wrap);
}
function attachInteractiveQuiz(parentBubble, quizData) {
const questions = quizData.questions || new Array();
if (!questions.length) return;
let score = 0;
const box = document.createElement('div');
box.style.cssText = 'margin-top:12px;background:rgba(15,23,42,0.85);border:1px solid #38bdf8;border-radius:14px;padding:14px;';
const head = document.createElement('div');
head.style.cssText = 'font-weight:700;color:#ffd700;margin-bottom:10px;display:flex;justify-content:space-between;';
head.innerHTML = '🎯 ' + (quizData.topic || 'Quiz') + 'Score: 0 / ' + questions.length + '';
const scoreBadge = head.querySelector('span:last-child');
box.appendChild(head);
const letters = new Array('A', 'B', 'C', 'D');
questions.forEach((item, idx) => {
const qCard = document.createElement('div');
qCard.style.marginBottom = '10px';
const qt = document.createElement('div');
qt.style.cssText = 'font-weight:600;margin-bottom:6px;';
qt.textContent = (idx + 1) + '. ' + item.q;
qCard.appendChild(qt);
let locked = false;
const opts = item.options || new Array();
opts.forEach((opt, oIdx) => {
const b = document.createElement('button');
b.type = 'button';
b.textContent = letters.at(oIdx) + '. ' + opt;
b.style.cssText = 'display:block;width:100%;text-align:left;margin-bottom:5px;padding:7px 10px;border-radius:8px;border:1px solid rgba(255,255,255,0.2);background:rgba(255,255,255,0.08);color:#fff;cursor:pointer;';
b.onclick = () => {
if (locked) return;
locked = true;
if (oIdx === item.answer) { score++; b.style.background = '#16a34a'; }
else { b.style.background = '#dc2626'; }
scoreBadge.textContent = 'Score: ' + score + ' / ' + questions.length;
};
qCard.appendChild(b);
});
box.appendChild(qCard);
});
parentBubble.appendChild(box);
}
async function openLensScanner() {
const modal = document.getElementById('scanner-modal');
const video = document.getElementById('scanner-video');
if (!modal || !video) { if (lensFileInput) lensFileInput.click(); return; }
modal.classList.remove('hidden');
modal.style.display = 'flex';
try {
cameraStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: scannerFacingMode }, audio: false });
video.srcObject = cameraStream;
} catch (e) { closeLensScanner(); if (lensFileInput) lensFileInput.click(); }
}
async function flipScannerCamera() {
scannerFacingMode = scannerFacingMode === 'environment' ? 'user' : 'environment';
if (cameraStream) cameraStream.getTracks().forEach(t => t.stop());
const video = document.getElementById('scanner-video');
try {
cameraStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: scannerFacingMode }, audio: false });
video.srcObject = cameraStream;
} catch (e) {}
}
function closeLensScanner() {
stopLiveAutoScan();
const modal = document.getElementById('scanner-modal');
if (modal) { modal.classList.add('hidden'); modal.style.display = 'none'; }
if (cameraStream) { cameraStream.getTracks().forEach(t => t.stop()); cameraStream = null; }
}
function captureLensScan() {
const video = document.getElementById('scanner-video');
const canvas = document.getElementById('scanner-canvas');
if (!video || !canvas) return;
canvas.width = video.videoWidth || 640;
canvas.height = video.videoHeight || 480;
canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
selectedLensImage = canvas.toDataURL('image/png');
if (lensPreviewImg) lensPreviewImg.src = selectedLensImage;
if (lensPreviewBar) { lensPreviewBar.classList.remove('hidden'); lensPreviewBar.style.display = 'flex'; }
closeLensScanner();
}
function toggleLiveAutoScan() {
const btn = document.getElementById('live-auto-btn');
const hud = document.getElementById('live-scan-hud');
isLiveScanning = !isLiveScanning;
if (isLiveScanning) {
if (btn) { btn.textContent = '⏹ Stop Live'; btn.style.background = '#16a34a'; }
if (hud) hud.style.display = 'block';
runSingleLiveFrameScan();
liveScanInterval = setInterval(runSingleLiveFrameScan, 5500);
} else { stopLiveAutoScan(); }
}
function stopLiveAutoScan() {
isLiveScanning = false;
if (liveScanInterval) { clearInterval(liveScanInterval); liveScanInterval = null; }
const btn = document.getElementById('live-auto-btn');
const hud = document.getElementById('live-scan-hud');
if (btn) { btn.textContent = '🔴 Live Voice Help'; btn.style.background = '#ef4444'; }
if (hud) hud.style.display = 'none';
}
async function runSingleLiveFrameScan() {
if (!isLiveScanning) return;
const video = document.getElementById('scanner-video');
const canvas = document.getElementById('scanner-canvas');
const hud = document.getElementById('live-scan-hud');
if (!video || !canvas || !video.videoWidth) return;
canvas.width = 480;
canvas.height = Math.round((video.videoHeight / video.videoWidth) * 480) || 360;
canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
const frame = canvas.toDataURL('image/jpeg', 0.75);
try {
const res = await fetch('/api/chat', {
method: 'POST',
headers: { 'Content-Type': 'application/json' },
body: JSON.stringify({ message: 'Live Camera Scan: Give short 3-step voice guidance on what the camera is pointing at.', image: frame, language: getSelectedLanguage().langName, session_id: currentSessionId, user_key: activeUserKey })
});
const data = await res.json();
if (data.reply && isLiveScanning && hud) { hud.textContent = data.reply; speakText(data.reply); }
} catch (e) {}
}
function openBookToVideo() { openLensScanner(); }
function scanBookToVideoNow() { captureLensScan(); userInput.value = 'Book-to-Video: Summarize this page and find an animated explainer video.'; chatForm.dispatchEvent(new Event('submit')); }
function quickLensPrompt(p) { userInput.value = p; chatForm.dispatchEvent(new Event('submit')); }
function quickLocalPrompt(p) { userInput.value = p; chatForm.dispatchEvent(new Event('submit')); }
function triggerStudioMode(mode) {
const topic = userInput.value.trim();
if (mode === 'homework') userInput.value = 'Homework Help: ' + (topic || 'Solve this scanned problem');
else if (mode === 'revision') userInput.value = 'Quick Revision: ' + (topic || 'Summarize this topic');
else if (mode === 'quiz') userInput.value = 'interactive_quiz_json: ' + (topic || 'General Science');
chatForm.dispatchEvent(new Event('submit'));
}
function triggerGenerateOrEditImage() {
const text = userInput.value.trim();
if (!text) { alert('Type what image to create or how to edit your photo!'); return; }
if (!selectedLensImage && !text.toLowerCase().startsWith('generate image')) userInput.value = 'Generate image: ' + text;
else if (selectedLensImage && !text.toLowerCase().startsWith('edit image')) userInput.value = 'Edit image: ' + text;
chatForm.dispatchEvent(new Event('submit'));
}
if (lensBtn) lensBtn.addEventListener('click', () => lensFileInput.click());
if (lensFileInput) {
lensFileInput.addEventListener('change', () => {
const file = lensFileInput.files.item(0);
if (!file) return;
const reader = new FileReader();
reader.onload = () => { selectedLensImage = reader.result; lensPreviewImg.src = selectedLensImage; lensPreviewBar.classList.remove('hidden'); lensPreviewBar.style.display = 'flex'; };
reader.readAsDataURL(file);
});
}
if (lensClearBtn) {
lensClearBtn.addEventListener('click', () => { selectedLensImage = null; lensFileInput.value = ''; lensPreviewBar.classList.add('hidden'); lensPreviewBar.style.display = 'none'; });
}
async function handlePdfUpload(event) {
const file = event.target.files.item(0);
if (!file) return;
const action = prompt('Task for "' + file.name + '":', 'Summarize into key points and 5 exam questions') || 'Summarize';
appendMessage('📄 ' + file.name + ': ' + action, true);
const b = appendMessage('Reading document...', false);
const fd = new FormData();
fd.append('file', file); fd.append('action', action); fd.append('language', getSelectedLanguage().langName);
fd.append('session_id', currentSessionId); fd.append('user_key', activeUserKey);
event.target.value = '';
try {
const res = await fetch('/api/upload-pdf', { method: 'POST', body: fd });
const data = await res.json();
b.textContent = data.reply || data.error || 'Error reading PDF.';
if (data.reply) { saveOfflineStudyNote('PDF: ' + file.name, data.reply); loadSavedSessions(); }
} catch (err) { b.textContent = 'PDF error: ' + err.message; }
}
function openExamCountdown() {
const name = prompt('Exam Name:', 'Board Exam');
if (!name) return;
const dt = prompt('Exam Date (YYYY-MM-DD):', '2027-02-20');
if (!dt) return;
const days = Math.ceil((new Date(dt + 'T09:00:00') - new Date()) / 86400000);
const msg = '⏳ Exam Countdown: ' + days + ' days left for ' + name + ' (' + dt + ')!';
appendMessage(msg, false); speakText(msg);
}
function openLocalCivicHelper() {
const issue = prompt('Local issue (e.g., Power cut MahaVitaran, Water supply KDMC):', 'Power cut complaint');
if (!issue) return;
userInput.value = 'Write an official complaint application in Marathi and English for: ' + issue + ' (Dombivli / Kalyan, Maharashtra).';
chatForm.dispatchEvent(new Event('submit'));
}
function showWeeklyStudyReport() {
const notes = JSON.parse(localStorage.getItem('dhruvin_offline_notes') || '[]');
const report = '📊 DHRUVIN AI STUDY REPORT\nSaved Notes & Quizzes: ' + notes.length + '\nStatus: On Track!';
appendMessage(report, false);
}
function saveOfflineStudyNote(title, content) {
if (!content || content.startsWith('Thinking')) return;
try {
const notes = JSON.parse(localStorage.getItem('dhruvin_offline_notes') || '[]');
notes.unshift({ title: title.slice(0, 45), content: content, time: new Date().toLocaleString() });
localStorage.setItem('dhruvin_offline_notes', JSON.stringify(notes.slice(0, 40)));
} catch (e) {}
}
function renderOfflineNotes() {
const list = document.getElementById('offline-notes-list');
if (!list) return;
const notes = JSON.parse(localStorage.getItem('dhruvin_offline_notes') || '[]');
list.innerHTML = notes.length ? '' : 'No offline notes saved yet.';
notes.forEach(n => {
const d = document.createElement('div');
d.style.cssText = 'background:rgba(255,255,255,0.08);border-radius:12px;padding:12px;margin-bottom:8px;';
d.innerHTML = '' + n.title + ' ' + n.time + '' + n.content + '';
list.appendChild(d);
});
}
function clearOfflineNotes() { localStorage.removeItem('dhruvin_offline_notes'); renderOfflineNotes(); }
function runOfflineCalc() {
const inp = document.getElementById('offline-calc-in');
const out = document.getElementById('offline-calc-out');
if (!inp || !out) return;
const expr = inp.value.replace(/[^0-9+\-*/().% ]/g, '');
try { out.textContent = '= ' + Function('"use strict"; return (' + expr + ')')(); }
catch (e) { out.textContent = 'Invalid'; }
}
function stopFriendPolling() { if (friendPollTimer) { clearInterval(friendPollTimer); friendPollTimer = null; } }
function joinFriendRoom() {
const inp = document.getElementById('friend-room-input');
activeFriendRoom = (inp ? inp.value.trim() : 'DHRUVIN-SQUAD').replace(/[^a-zA-Z0-9_-]/g, '').toUpperCase() || 'DHRUVIN-SQUAD';
if (inp) inp.value = activeFriendRoom;
lastFriendMsgCount = 0;
loadFriendMessages();
stopFriendPolling();
friendPollTimer = setInterval(loadFriendMessages, 2500);
}
function copyFriendRoomInvite() {
const txt = 'Join Dhruvin AI Friends Chat! Open ' + window.location.origin + ' -> 👥 Friends Chat -> Room Code: ' + activeFriendRoom;
if (navigator.clipboard) navigator.clipboard.writeText(txt);
alert('Invite copied:\n' + txt);
}
function startQuickFriendBattle() {
const topic = prompt('Quiz Battle Topic:', 'Science');
if (!topic) return;
document.getElementById('friends-input').value = '@battle ' + topic.trim();
document.getElementById('friends-chat-form').dispatchEvent(new Event('submit'));
}
async function loadFriendMessages() {
const box = document.getElementById('friends-messages');
if (!box) return;
try {
const res = await fetch('/api/room/messages?room=' + encodeURIComponent(activeFriendRoom));
const data = await res.json();
const msgs = data.messages || new Array();
if (msgs.length === lastFriendMsgCount) return;
lastFriendMsgCount = msgs.length;
box.innerHTML = '';
msgs.forEach(m => {
const isMe = m.user_key === activeUserKey;
const div = document.createElement('div');
div.className = 'message ' + (isMe ? 'user-message' : 'bot-message');
div.innerHTML = '' + (isMe ? 'You' : m.sender) + '' + m.message + '';
box.appendChild(div);
});
box.scrollTop = box.scrollHeight;
} catch (e) {}
}
async function sendFriendMessage(e) {
e.preventDefault();
const inp = document.getElementById('friends-input');
const text = inp.value.trim();
if (!text) return;
inp.value = '';
await fetch('/api/room/send', {
method: 'POST',
headers: { 'Content-Type': 'application/json' },
body: JSON.stringify({ room: activeFriendRoom, message: text, user_key: activeUserKey, language: getSelectedLanguage().langName })
});
loadFriendMessages();
}
async function loadSavedContacts() {
    const bar = document.getElementById('saved-contacts-bar');
    if (!bar) return;
    try {
        const res = await fetch('/api/contacts?user_key=' + encodeURIComponent(activeUserKey));
        const data = await res.json();
        bar.innerHTML = '<span style="font-size:0.78rem;color:#aaa;">Contacts:</span>';
        const contacts = data.contacts || new Array();
        contacts.forEach(c => {
            const pill = document.createElement('div');
            pill.style.cssText = 'display:inline-flex;align-items:center;gap:5px;background:rgba(255,255,255,0.12);border:1px solid rgba(138,180,248,0.45);padding:4px 10px;border-radius:14px;font-size:0.8rem;';

            const nameSpan = document.createElement('span');
            nameSpan.textContent = (c.is_app_user ? '👤 ' : '📱 ') + c.name;
            nameSpan.style.cssText = 'cursor:pointer;font-weight:600;color:#fff;';
            nameSpan.title = c.is_app_user ? 'Click to Chat in App' : ('Phone Contact: ' + c.key);
            if (c.is_app_user) {
                nameSpan.onclick = () => {
                    const pair = new Array(activeUserKey, c.key).sort().join('_');
                    let h = 0;
                    for (let i = 0; i < pair.length; i++) { h = ((h << 5) - h) + pair.charCodeAt(i); h |= 0; }
                    document.getElementById('friend-room-input').value = 'DM_' + Math.abs(h).toString(36).toUpperCase();
                    joinFriendRoom();
                };
            }
            pill.appendChild(nameSpan);

            if (c.key && c.key.startsWith('+')) {
                const callLink = document.createElement('a');
                callLink.href = 'tel:' + c.key;
                callLink.textContent = '📞 Call';
                callLink.style.cssText = 'background:#16a34a;color:#fff;padding:2px 7px;border-radius:10px;text-decoration:none;font-size:0.74rem;font-weight:700;';
                pill.appendChild(callLink);

                const digitsOnly = c.key.replace(/\D/g, '');
                const waLink = document.createElement('a');
                waLink.href = ('https://' + 'wa.me/' + digitsOnly) + '?text=' + encodeURIComponent('Hi ' + c.name + ', calling/messaging you from Dhruvin AI!');
                waLink.target = '_blank';
                waLink.rel = 'noopener noreferrer';
                waLink.textContent = '💬 WA';
                waLink.style.cssText = 'background:#25D366;color:#111;padding:2px 7px;border-radius:10px;text-decoration:none;font-size:0.74rem;font-weight:700;';
                pill.appendChild(waLink);
            }

            bar.appendChild(pill);
        });
    } catch (e) {}
}

async function addNewContactPrompt() {
    const q = prompt("Enter 10-digit Mobile Number (works even if they don't have the app) or Email:");
    if (!q) return;
    const nick = prompt("Enter Contact Name (e.g. Mom, Dad, Rahul):") || '';
    const res = await fetch('/api/contacts/add', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_key: activeUserKey, query: q.trim(), nickname: nick.trim() })
    });
    const data = await res.json();
    if (!res.ok) { alert(data.error || 'Could not save contact'); return; }
    loadSavedContacts();
}

let isMap3D = true;
let mapFallbackIframe = false;
let endMapMarker = null;
let mapSuggestTimer = null;

function setOsmIframeFallback(el, lat, lon) {
    mapFallbackIframe = true;
    const d = 0.012;
    const bbox = (lon - d) + '%2C' + (lat - d) + '%2C' + (lon + d) + '%2C' + (lat + d);
    el.innerHTML = '<iframe src="https://openstreetmap.org' + bbox + '&layer=mapnik&marker=' + lat + '%2C' + lon + '" style="width:100%;height:100%;min-height:400px;border:none;display:block;"></iframe>';
}

function initDhruvinMap() {
    const el = document.getElementById('dhruvin-leaflet-map');
    if (!el) return;
    setTimeout(() => {
        if (typeof maplibregl === 'undefined') { setOsmIframeFallback(el, 19.2183, 73.0867); return; }
        if (!dhruvinMap) {
            try {
                el.innerHTML = '';
                const osmA = 'https://a.tile.' + 'openstreetmap.org/{z}/{x}/{y}.png';
                const osmB = 'https://b.tile.' + 'openstreetmap.org/{z}/{x}/{y}.png';
                const satA = 'https://server.' + 'https://arcgisonline.com{z}/{y}/{x}';
                dhruvinMap = new maplibregl.Map({
                    container: 'dhruvin-leaflet-map',
                    style: {
                        version: 8,
                        sources: {
                            streets: { type: 'raster', tiles: new Array(osmA, osmB), tileSize: 256, maxzoom: 19 },
                            satellite: { type: 'raster', tiles: new Array(satA), tileSize: 256, maxzoom: 17 }
                        },
                        layers: [
                            { id: 'street-base', type: 'raster', source: 'streets', paint: { 'raster-opacity': 1 } },
                            { id: 'sat-layer', type: 'raster', source: 'satellite', paint: { 'raster-opacity': 0.42 } }
                        ]
                    },
                    center: new Array(73.0867, 19.2183),
                    zoom: 15,
                    pitch: 55,
                    bearing: -15
                });
                dhruvinMap.addControl(new maplibregl.NavigationControl(), 'top-right');
                dhruvinMapMarker = new maplibregl.Marker({ color: '#00f2fe' }).setLngLat(new Array(73.0867, 19.2183)).addTo(dhruvinMap);
            } catch (err) { setOsmIframeFallback(el, 19.2183, 73.0867); }
        }
        if (dhruvinMap) {
            dhruvinMap.resize();
            setTimeout(() => { if (dhruvinMap) dhruvinMap.resize(); }, 400);
        }
    }, 120);
}

function toggleMap3DTilt() {
    if (!dhruvinMap) return;
    isMap3D = !isMap3D;
    dhruvinMap.easeTo({ pitch: isMap3D ? 55 : 0, bearing: isMap3D ? -15 : 0, duration: 700 });
    const btn = document.getElementById('map-3d-btn');
    if (btn) btn.textContent = isMap3D ? '🏢 3D View' : '🗺️ 2D Flat';
}

function jumpMapCoords(lat, lon, label) {
    const el = document.getElementById('dhruvin-leaflet-map');
    const banner = document.getElementById('map-route-banner');
    if (banner && label) {
        banner.style.display = 'flex';
        banner.classList.remove('hidden');
        banner.innerHTML = '<span>📍 <strong>' + label + '</strong></span><button type="button" class="icon-btn" style="padding:3px 10px;font-size:0.78rem;" onclick="clearMapRoute()">✕</button>';
    }
    if (mapFallbackIframe && el) { setOsmIframeFallback(el, lat, lon); return; }
    initDhruvinMap();
    setTimeout(() => {
        if (dhruvinMap) {
            dhruvinMap.flyTo({ center: new Array(lon, lat), zoom: 16, pitch: isMap3D ? 55 : 0, speed: 1.5 });
            if (dhruvinMapMarker) dhruvinMapMarker.setLngLat(new Array(lon, lat)).setPopup(new maplibregl.Popup().setHTML('<b>' + label + '</b>')).addTo(dhruvinMap);
        } else if (el) { setOsmIframeFallback(el, lat, lon); }
    }, 180);
}

function locateMeOnMap() {
    if (navigator.geolocation) {
        navigator.geolocation.getCurrentPosition(p => jumpMapCoords(p.coords.latitude, p.coords.longitude, '📍 Your GPS Location'));
    }
}

function liveMapSuggest() {
    clearTimeout(mapSuggestTimer);
    const inp = document.getElementById('map-search-input');
    const box = document.getElementById('map-suggestions-box');
    const q = inp ? inp.value.trim() : '';
    if (!box) return;
    if (q.length < 2) { box.classList.add('hidden'); box.innerHTML = ''; return; }
    mapSuggestTimer = setTimeout(async () => {
        try {
            const res = await fetch('/api/map-search?q=' + encodeURIComponent(q));
            const data = await res.json();
            const results = data.results || new Array();
            if (!results.length) { box.classList.add('hidden'); return; }
            box.innerHTML = '';
            results.forEach(item => {
                const row = document.createElement('div');
                row.style.cssText = 'padding:10px 12px;border-bottom:1px solid rgba(255,255,255,0.12);cursor:pointer;font-size:0.86rem;color:#f4f4f6;';
                row.textContent = '📍 ' + item.label;
                row.onclick = () => { inp.value = item.label; box.classList.add('hidden'); jumpMapCoords(item.lat, item.lon, item.label); };
                box.appendChild(row);
            });
            box.classList.remove('hidden');
        } catch (e) {}
    }, 300);
}

function drawRouteOn3DMap(routeData) {
    initDhruvinMap();
    const s = routeData.start;
    const e = routeData.end;
    const banner = document.getElementById('map-route-banner');
    if (banner) {
        banner.style.display = 'flex';
        banner.classList.remove('hidden');
        banner.innerHTML = '<span>🛣️ <strong>' + routeData.distance_km + ' km</strong> (~' + routeData.duration_min + ' min): ' + s.label + ' → ' + e.label + '</span><button type="button" class="icon-btn" style="padding:3px 10px;font-size:0.78rem;" onclick="clearMapRoute()">✕</button>';
    }
    if (!dhruvinMap) { const el = document.getElementById('dhruvin-leaflet-map'); if (el) setOsmIframeFallback(el, e.lat, e.lon); return; }
    const coords = routeData.coordinates || new Array(new Array(s.lon, s.lat), new Array(e.lon, e.lat));
    if (dhruvinMapMarker) dhruvinMapMarker.setLngLat(new Array(s.lon, s.lat));
    if (endMapMarker) endMapMarker.remove();
    endMapMarker = new maplibregl.Marker({ color: '#ef4444' }).setLngLat(new Array(e.lon, e.lat)).addTo(dhruvinMap);
    const geojson = { type: 'Feature', geometry: { type: 'LineString', coordinates: coords } };
    const drawFn = () => {
        if (dhruvinMap.getSource('dhruvin-route-src')) dhruvinMap.getSource('dhruvin-route-src').setData(geojson);
        else {
            dhruvinMap.addSource('dhruvin-route-src', { type: 'geojson', data: geojson });
            dhruvinMap.addLayer({ id: 'dhruvin-route-line', type: 'line', source: 'dhruvin-route-src', layout: { 'line-join': 'round', 'line-cap': 'round' }, paint: { 'line-color': '#00f2fe', 'line-width': 6 } });
        }
    };
    if (dhruvinMap.isStyleLoaded()) drawFn(); else dhruvinMap.once('load', drawFn);
    const bounds = new maplibregl.LngLatBounds();
    coords.forEach(c => bounds.extend(c));
    dhruvinMap.fitBounds(bounds, { padding: 60, pitch: isMap3D ? 55 : 0, duration: 1100 });
}

function clearMapRoute() {
    const banner = document.getElementById('map-route-banner');
    if (banner) { banner.style.display = 'none'; banner.classList.add('hidden'); }
    if (endMapMarker) { endMapMarker.remove(); endMapMarker = null; }
    if (dhruvinMap && dhruvinMap.getLayer('dhruvin-route-line')) { dhruvinMap.removeLayer('dhruvin-route-line'); dhruvinMap.removeSource('dhruvin-route-src'); }
}

async function searchMapPlace() {
    const inp = document.getElementById('map-search-input');
    const box = document.getElementById('map-suggestions-box');
    if (box) box.classList.add('hidden');
    const q = inp ? inp.value.trim() : '';
    if (!q) return;
    initDhruvinMap();
    const m = q.match(/^(.+?)\s+to\s+(.+)$/i);
    if (m) {
        const res = await fetch('/api/map-route?start=' + encodeURIComponent(m.at(1).trim()) + '&end=' + encodeURIComponent(m.at(2).trim()));
        const data = await res.json();
        if (!res.ok) { alert(data.error || 'Route not found'); return; }
        drawRouteOn3DMap(data);
        return;
    }
    clearMapRoute();
    const res = await fetch('/api/map-search?q=' + encodeURIComponent(q));
    const data = await res.json();
    const results = data.results || new Array();
    if (!results.length) { alert('Place not found. Pick from 📌 All Local Places!'); return; }
    jumpMapCoords(results.at(0).lat, results.at(0).lon, results.at(0).label);
}

if (chatForm) {
chatForm.addEventListener('submit', async (e) => {
e.preventDefault();
const text = userInput.value.trim();
if (!text && !selectedLensImage) return;
const userBubble = appendMessage(text || '📷 Analyze this image', true);
if (selectedLensImage) {
const img = document.createElement('img'); img.src = selectedLensImage; img.className = 'chat-lens-img';
userBubble.prepend(img);
}
const imagePayload = selectedLensImage;
userInput.value = ''; selectedLensImage = null; if (lensFileInput) lensFileInput.value = '';
if (lensPreviewBar) { lensPreviewBar.classList.add('hidden'); lensPreviewBar.style.display = 'none'; }
const thinkingBubble = appendMessage('Thinking...', false);
const { langName } = getSelectedLanguage();
try {
const res = await fetch('/api/chat', {
method: 'POST',
headers: { 'Content-Type': 'application/json' },
body: JSON.stringify({ message: text, image: imagePayload, language: langName, session_id: currentSessionId, user_key: activeUserKey })
});
const data = await res.json();
if (!res.ok) { thinkingBubble.textContent = data.error || 'Error'; return; }
thinkingBubble.textContent = data.reply;
speakText(data.reply);
saveOfflineStudyNote(text || 'Note', data.reply);
if (data.theme && data.theme.startsWith('theme-')) {
document.body.className = data.theme;
if (themeSelect) themeSelect.value = data.theme;
localStorage.setItem('dhruvin_theme', data.theme);
}
if (data.quiz && data.quiz.questions) attachInteractiveQuiz(thinkingBubble, data.quiz);
if (data.generated_image) attachGeneratedImage(thinkingBubble, data.generated_image);
if (data.video && (data.video.id || data.video.search_query)) attachVideoCard(thinkingBubble, data.video.id, data.video.title, data.video.search_query);
loadSavedSessions();
} catch (err) {
thinkingBubble.textContent = 'Network error: ' + err.message;
}
});
}


function handleBottomStudioSelect(val) {
    if (val === 'homework' || val === 'revision' || val === 'quiz') triggerStudioMode(val);
    else if (val === 'book') openBookToVideo();
    else if (val === 'pdf') document.getElementById('pdf-file-input').click();
    else if (val === 'train') quickLocalPrompt('Mumbai Central Line local train & metro guide from Dombivli / Kalyan to Thane, Dadar, and CSMT (fast vs slow tips).');
    else if (val === 'exam') openExamCountdown();
    else if (val === 'report') showWeeklyStudyReport();
    else if (val === 'civic') openLocalCivicHelper();
    else if (val === 'map') openDhruvinMap();
}



function toggleMobileSavedChats() {
    const sb = document.querySelector('.sidebar');
    if (sb) {
        sb.classList.toggle('open');
        if (sb.classList.contains('open')) loadSavedSessions();
    }
}
