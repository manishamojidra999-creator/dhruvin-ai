window.addEventListener('DOMContentLoaded', () => {
    const splash = document.getElementById('splash-screen');
    if (splash) {
        setTimeout(() => splash.classList.add('fade-out'), 1900);
    }
});

const themeSelect = document.getElementById('theme-select');
const savedTheme = localStorage.getItem('dhruvin_theme') || 'theme-rainbow';
document.body.className = savedTheme;
themeSelect.value = savedTheme;

themeSelect.addEventListener('change', () => {
    document.body.className = themeSelect.value;
    localStorage.setItem('dhruvin_theme', themeSelect.value);
});

const authScreen = document.getElementById('auth-screen');
const mainApp = document.getElementById('main-app');
const authTabs = document.querySelectorAll('.auth-tab');
const emailForm = document.getElementById('email-form');
const mobileForm = document.getElementById('mobile-form');
const forgotForm = document.getElementById('forgot-form');
const otpForm = document.getElementById('otp-form');

const emailUsername = document.getElementById('email-username');
const emailInput = document.getElementById('email-input');
const emailError = document.getElementById('email-error');
const sendEmailOtpBtn = document.getElementById('send-email-otp-btn');

const mobileUsername = document.getElementById('mobile-username');
const countryCode = document.getElementById('country-code');
const mobileInput = document.getElementById('mobile-input');
const mobileError = document.getElementById('mobile-error');
const sendMobileOtpBtn = document.getElementById('send-mobile-otp-btn');

const forgotInput = document.getElementById('forgot-input');
const forgotResult = document.getElementById('forgot-result');
const forgotError = document.getElementById('forgot-error');

const otpSentInfo = document.getElementById('otp-sent-info');
const demoOtpBanner = document.getElementById('demo-otp-banner');
const otpInput = document.getElementById('otp-input');
const otpError = document.getElementById('otp-error');
const backAuthBtn = document.getElementById('back-auth-btn');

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
const externalLabel = document.getElementById('external-label');
const externalPopout = document.getElementById('external-popout');
const externalFrameHolder = document.getElementById('external-frame-holder');

let activeTab = 'email';
let activeTarget = '';
let activeUserKey = '';
let selectedLensImage = null;
let isVoiceReplyEnabled = true;
let currentSessionId = 'chat_' + Date.now();
function switchAuthTab(tabName) {
    activeTab = tabName;
    authTabs.forEach(t => t.classList.toggle('active', t.dataset.tab === tabName));
    emailForm.classList.toggle('hidden', tabName !== 'email');
    mobileForm.classList.toggle('hidden', tabName !== 'mobile');
    forgotForm.classList.toggle('hidden', tabName !== 'forgot');
    otpForm.classList.add('hidden');
    emailError.textContent = '';
    mobileError.textContent = '';
    forgotError.textContent = '';
    forgotResult.classList.add('hidden');
}

authTabs.forEach(tab => {
    tab.addEventListener('click', () => switchAuthTab(tab.dataset.tab));
});

function showAppForUser(username, userKey) {
    activeUserKey = userKey;
    authScreen.classList.add('hidden');
    mainApp.classList.remove('hidden');
    loggedUserLabel.textContent = '👤 ' + username + ' (' + userKey + ')';
    loggedUserLabel.title = username + ' - ' + userKey;
    loadSavedSessions();
}

function showLoginScreen() {
    activeUserKey = '';
    mainApp.classList.add('hidden');
    authScreen.classList.remove('hidden');
    switchAuthTab('email');
    otpInput.value = '';
}

fetch('/api/status')
    .then(res => res.json())
    .then(data => data.logged_in ? showAppForUser(data.username, data.user_key) : showLoginScreen())
    .catch(() => showLoginScreen());

emailForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    emailError.textContent = '';
    sendEmailOtpBtn.disabled = true;
    sendEmailOtpBtn.textContent = 'Sending OTP...';
    try {
        const res = await fetch('/api/send-otp', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                channel: 'email',
                username: emailUsername.value.trim(),
                email: emailInput.value.trim()
            })
        });
        const data = await res.json();
        if (!res.ok) {
            emailError.textContent = data.error || 'Could not send OTP.';
            return;
        }
        openOtpStep(data);
    } catch (err) {
        emailError.textContent = 'Error: ' + err.message;
    } finally {
        sendEmailOtpBtn.disabled = false;
        sendEmailOtpBtn.textContent = 'Send Email OTP';
    }
});

mobileForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    mobileError.textContent = '';
    sendMobileOtpBtn.disabled = true;
    sendMobileOtpBtn.textContent = 'Sending OTP...';
    try {
        const res = await fetch('/api/send-otp', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                channel: 'mobile',
                username: mobileUsername.value.trim(),
                cc: countryCode.value,
                mobile: mobileInput.value.trim()
            })
        });
        const data = await res.json();
        if (!res.ok) {
            mobileError.textContent = data.error || 'Could not send OTP.';
            return;
        }
        openOtpStep(data);
    } catch (err) {
        mobileError.textContent = 'Error: ' + err.message;
    } finally {
        sendMobileOtpBtn.disabled = false;
        sendMobileOtpBtn.textContent = 'Send Mobile OTP';
    }
});

function openOtpStep(data) {
    activeTarget = data.target;
    emailForm.classList.add('hidden');
    mobileForm.classList.add('hidden');
    forgotForm.classList.add('hidden');
    otpForm.classList.remove('hidden');
    otpError.textContent = '';
    otpSentInfo.textContent = 'Enter 6-digit OTP sent to ' + activeTarget;
    if (data.demo_otp) {
        demoOtpBanner.textContent = 'Verification OTP: ' + data.demo_otp;
        demoOtpBanner.classList.remove('hidden');
    } else {
        demoOtpBanner.classList.add('hidden');
    }
    otpInput.focus();
}

otpForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    otpError.textContent = '';
    try {
        const res = await fetch('/api/verify-otp', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ target: activeTarget, otp: otpInput.value.trim() })
        });
        const data = await res.json();
        if (!res.ok) {
            otpError.textContent = data.error || 'Invalid OTP.';
            return;
        }
        showAppForUser(data.username, data.user_key);
    } catch (err) {
        otpError.textContent = 'Verification error: ' + err.message;
    }
});

backAuthBtn.addEventListener('click', () => {
    otpInput.value = '';
    switchAuthTab(activeTab);
});

forgotForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    forgotError.textContent = '';
    forgotResult.classList.add('hidden');
    try {
        const res = await fetch('/api/forgot-username', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query: forgotInput.value.trim() })
        });
        const data = await res.json();
        if (!res.ok) {
            forgotError.textContent = data.error || 'Account not found.';
            return;
        }
        forgotResult.textContent = 'Found Username: ' + data.username + ' (' + data.account + ')';
        forgotResult.classList.remove('hidden');
    } catch (err) {
        forgotError.textContent = 'Error: ' + err.message;
    }
});

logoutBtn.addEventListener('click', async () => {
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    await fetch('/api/logout', { method: 'POST' });
    showLoginScreen();
});
async function loadSavedSessions() {
    try {
        const res = await fetch('/api/history?user_key=' + encodeURIComponent(activeUserKey));
        if (!res.ok) return;
        const data = await res.json();
        historyList.innerHTML = '';
        const sessions = data.sessions || new Array();
        sessions.forEach(s => {
            const item = document.createElement('div');
            item.className = 'history-item' + (s.session_id === currentSessionId ? ' active' : '');
            item.textContent = s.title;
            item.title = s.title;
            item.addEventListener('click', () => openSavedSession(s.session_id));
            historyList.appendChild(item);
        });
    } catch (e) {}
}

async function openSavedSession(sessionId) {
    currentSessionId = sessionId;
    engineSelect.value = 'dhruvin';
    externalView.classList.add('hidden');
    dhruvinView.classList.remove('hidden');
    externalFrameHolder.innerHTML = '';
    loadSavedSessions();
    try {
        const res = await fetch('/api/history/' + encodeURIComponent(sessionId) + '?user_key=' + encodeURIComponent(activeUserKey));
        if (!res.ok) return;
        const data = await res.json();
        chatMessages.innerHTML = '';
        const msgs = data.messages || new Array();
        msgs.forEach(m => {
            const bubble = appendMessage(m.message, m.sender === 'user');
            if (m.video && m.video.id) {
                attachVideoCard(bubble, m.video.id, m.video.title);
            }
        });
    } catch (e) {}
}

newChatBtn.addEventListener('click', () => {
    currentSessionId = 'chat_' + Date.now();
    engineSelect.value = 'dhruvin';
    externalView.classList.add('hidden');
    dhruvinView.classList.remove('hidden');
    externalFrameHolder.innerHTML = '';
    chatMessages.innerHTML = '<div class="message bot-message">New chat started! How can I help you?</div>';
    loadSavedSessions();
});

engineSelect.addEventListener('change', () => {
    const choice = engineSelect.value;
    if (choice === 'dhruvin') {
        externalView.classList.add('hidden');
        dhruvinView.classList.remove('hidden');
        return;
    }
    if (choice === 'google_web') {
        dhruvinView.classList.add('hidden');
        externalView.classList.remove('hidden');
        const inp = document.getElementById('inapp-search-input');
        if (inp) inp.focus();
        return;
    }
    if (choice === 'chatgpt_open') {
        engineSelect.value = 'dhruvin';
        const gptUrl = 'https://chatgpt.com';
        const isLocal = location.hostname === '127.0.0.1' || location.hostname === 'localhost';
        if (isLocal) {
            fetch('/api/open-chatgpt', { method: 'POST' }).catch(() => window.open(gptUrl, '_blank'));
        } else {
            window.open(gptUrl, '_blank', 'noopener,noreferrer');
        }
    }
});
const backToChatBtn = document.getElementById('back-to-chat-btn');
if (backToChatBtn) {
    backToChatBtn.addEventListener('click', () => {
        engineSelect.value = 'dhruvin';
        externalView.classList.add('hidden');
        dhruvinView.classList.remove('hidden');
    });
}
const inappSearchForm = document.getElementById('inapp-search-form');
if (inappSearchForm) {
    inappSearchForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const q = document.getElementById('inapp-search-input').value.trim();
        const box = document.getElementById('inapp-search-results');
        if (!q) return;
        document.getElementById('external-popout').href = 'https://google.com' + encodeURIComponent(q);
        box.innerHTML = '<div style="color:#5f6368;text-align:center;">Searching...</div>';
        try {
            const res = await fetch('/api/web-search', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ query: q })
            });
            const data = await res.json();
            box.innerHTML = '';
            if (!data.results || !data.results.length) {
                box.innerHTML = '<div style="color:#5f6368;text-align:center;">No results found.</div>';
                return;
            }
            data.results.forEach(r => {
                const item = document.createElement('a');
                item.href = r.url;
                item.target = '_blank';
                item.rel = 'noopener noreferrer';
                item.style.cssText = 'text-decoration:none;display:block;padding:12px 14px;border-radius:12px;border:1px solid #e8eaed;background:#f8f9fa;';
                item.innerHTML = '<div style="color:#1a0dab;font-size:1.05rem;font-weight:600;margin-bottom:3px;">' + r.title + '</div>' +
                                 '<div style="color:#006621;font-size:0.78rem;margin-bottom:4px;word-break:break-all;">' + r.url + '</div>' +
                                 '<div style="color:#4d5156;font-size:0.88rem;line-height:1.4;">' + r.snippet + '</div>';
                box.appendChild(item);
            });
        } catch (err) {
            box.innerHTML = '<div style="color:#d93025;text-align:center;">Search error: ' + err.message + '</div>';
        }
    });
}
function getSelectedLanguage() {
    const parts = languageSelect.value.split('|');
    return { langName: parts.at(0), langCode: parts.at(1) };
}

const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null;
if (SpeechRecognition) {
    recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.lang = getSelectedLanguage().langCode;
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
} else {
    voiceBtn.style.display = 'none';
}

languageSelect.addEventListener('change', () => {
    const selected = getSelectedLanguage();
    if (recognition) recognition.lang = selected.langCode;
    userInput.placeholder = 'Message Dhruvin AI in ' + selected.langName + '...';
});

ttsToggleBtn.addEventListener('click', () => {
    isVoiceReplyEnabled = !isVoiceReplyEnabled;
    ttsToggleBtn.textContent = isVoiceReplyEnabled ? '🔊 Voice On' : '🔇 Voice Off';
    if (!isVoiceReplyEnabled && 'speechSynthesis' in window) window.speechSynthesis.cancel();
});

function speakText(text) {
    if (!isVoiceReplyEnabled || !('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = getSelectedLanguage().langCode;
    window.speechSynthesis.speak(utterance);
}

function appendMessage(text, isUser) {
    const div = document.createElement('div');
    div.className = 'message ' + (isUser ? 'user-message' : 'bot-message');
    div.textContent = text;
    chatMessages.appendChild(div);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    return div;
}

function attachVideoCard(parentBubble, videoId, videoTitle, searchQuery) {
    const card = document.createElement('div');
    card.className = 'video-card';
    const ytHost = 'https://www.' + 'youtube.com';
    if (videoId) {
        const embedSrc = ytHost + '/embed/' + encodeURIComponent(videoId) + '?playsinline=1&rel=0';
        const watchUrl = ytHost + '/watch?v=' + encodeURIComponent(videoId);
        card.innerHTML =
            '<iframe src="' + embedSrc + '" referrerpolicy="strict-origin-when-cross-origin" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen loading="lazy"></iframe>' +
            '<div class="video-card-title" style="display:flex;justify-content:space-between;align-items:center;">' +
            '<span>' + (videoTitle || 'Related Video') + '</span>' +
            '<a href="' + watchUrl + '" target="_blank" rel="noopener noreferrer" style="color:#00f2fe;text-decoration:none;font-size:0.78rem;">? YouTube</a>' +
            '</div>';
    } else {
        const q = encodeURIComponent(searchQuery || videoTitle || 'YouTube');
        const searchUrl = ytHost + '/results?search_query=' + q;
        card.innerHTML =
            '<a href="' + searchUrl + '" target="_blank" rel="noopener noreferrer" style="display:flex;align-items:center;gap:12px;padding:12px 14px;text-decoration:none;color:#fff;background:rgba(255,0,0,0.18);">' +
            '<div style="width:42px;height:30px;background:#ff0000;border-radius:8px;display:flex;align-items:center;justify-content:center;font-weight:700;">?</div>' +
            '<div style="font-size:0.88rem;font-weight:600;color:#8ab4f8;">' + (videoTitle || 'Watch on YouTube') + '</div>' +
            '</a>';
    }
    parentBubble.appendChild(card);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function attachGeneratedImage(parentBubble, imgSrc) {
    const wrap = document.createElement('div');
    wrap.style.marginTop = '10px';
    wrap.innerHTML =
        '<img src="' + imgSrc + '" alt="Generated AI Image" style="max-width:300px;border-radius:14px;display:block;border:1px solid rgba(255,255,255,0.2);">' +
        '<a href="' + imgSrc + '" download="dhruvin-ai-image.jpg" target="_blank" style="display:inline-block;margin-top:6px;padding:5px 12px;border-radius:12px;background:rgba(0,210,255,0.2);color:#00f2fe;text-decoration:none;font-size:0.82rem;font-weight:600;">? Download Image</a>';
    parentBubble.appendChild(wrap);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

lensBtn.addEventListener('click', () => lensFileInput.click());

lensFileInput.addEventListener('change', () => {
    const file = lensFileInput.files.item(0);
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
        selectedLensImage = reader.result;
        lensPreviewImg.src = selectedLensImage;
        lensPreviewBar.classList.remove('hidden');
        userInput.placeholder = 'Ask about this image (or press Send)...';
        userInput.focus();
    };
    reader.readAsDataURL(file);
});

lensClearBtn.addEventListener('click', () => {
    selectedLensImage = null;
    lensFileInput.value = '';
    lensPreviewBar.classList.add('hidden');
    userInput.placeholder = 'Message Dhruvin AI or scan with Lens...';
});

chatForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const text = userInput.value.trim();
    if (!text && !selectedLensImage) return;

    const userBubble = appendMessage(text || '📷 Analyze this image', true);
    if (selectedLensImage) {
        const img = document.createElement('img');
        img.src = selectedLensImage;
        img.className = 'chat-lens-img';
        userBubble.prepend(img);
    }

    const imagePayload = selectedLensImage;
    userInput.value = '';
    selectedLensImage = null;
    lensFileInput.value = '';
    lensPreviewBar.classList.add('hidden');

    const thinkingBubble = appendMessage('Thinking...', false);
    const { langName } = getSelectedLanguage();
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 20000);
    try {
        const res = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            signal: controller.signal,
            body: JSON.stringify({
                message: text,
                image: imagePayload,
                language: langName,
                session_id: currentSessionId,
                user_key: activeUserKey
            })
        });
        clearTimeout(timer);
        const data = await res.json();
        if (!res.ok) {
            thinkingBubble.textContent = data.error || 'Error getting response.';
            return;
        }
        thinkingBubble.textContent = data.reply;
        speakText(data.reply);
        if (data.video && data.video.id) attachVideoCard(thinkingBubble, data.video.id, data.video.title);
        loadSavedSessions();
    } catch (err) {
        clearTimeout(timer); thinkingBubble.textContent = err.name === 'AbortError' ? 'Server waking up or busy?please tap Send again!' : ('Network error: ' + err.message);
    }
});



