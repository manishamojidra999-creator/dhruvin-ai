const authScreen = document.getElementById('auth-screen');
const mainApp = document.getElementById('main-app');
const mobileForm = document.getElementById('mobile-form');
const mobileInput = document.getElementById('mobile-input');
const mobileError = document.getElementById('mobile-error');
const sendOtpBtn = document.getElementById('send-otp-btn');
const otpForm = document.getElementById('otp-form');
const otpSentInfo = document.getElementById('otp-sent-info');
const demoOtpBanner = document.getElementById('demo-otp-banner');
const otpInput = document.getElementById('otp-input');
const otpError = document.getElementById('otp-error');
const changeNumberBtn = document.getElementById('change-number-btn');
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

const dhruvinView = document.getElementById('dhruvin-view');
const externalView = document.getElementById('external-view');
const externalLabel = document.getElementById('external-label');
const externalPopout = document.getElementById('external-popout');
const externalFrameHolder = document.getElementById('external-frame-holder');

let activeMobileNumber = '';
let isVoiceReplyEnabled = true;
let currentSessionId = 'chat_' + Date.now();

function showAppForUser(mobile) {
    authScreen.classList.add('hidden');
    mainApp.classList.remove('hidden');
    loggedUserLabel.textContent = 'Mobile: ' + mobile;
    loadSavedSessions();
}

function showLoginScreen() {
    mainApp.classList.add('hidden');
    authScreen.classList.remove('hidden');
    otpForm.classList.add('hidden');
    mobileForm.classList.remove('hidden');
    otpInput.value = '';
    mobileError.textContent = '';
    otpError.textContent = '';
}

fetch('/api/status')
    .then(res => res.json())
    .then(data => data.logged_in ? showAppForUser(data.mobile) : showLoginScreen())
    .catch(() => showLoginScreen());

async function loadSavedSessions() {
    try {
        const res = await fetch('/api/history');
        if (!res.ok) return;
        const data = await res.json();
        historyList.innerHTML = '';
        (data.sessions || []).forEach(s => {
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
        const res = await fetch('/api/history/' + encodeURIComponent(sessionId));
        if (!res.ok) return;
        const data = await res.json();
        chatMessages.innerHTML = '';
        (data.messages || []).forEach(m => {
            const bubble = appendMessage(m.message, m.sender === 'user');
            if (m.video && m.video.id) {
                attachVideoCard(bubble, m.video.id, m.video.title);
            }
        });
    } catch (e) {}
}

mobileForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    mobileError.textContent = '';
    sendOtpBtn.disabled = true;
    sendOtpBtn.textContent = 'Sending OTP...';
    try {
        const res = await fetch('/api/send-otp', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ mobile: mobileInput.value.trim() })
        });
        const data = await res.json();
        if (!res.ok) {
            mobileError.textContent = data.error || 'Could not send OTP.';
            return;
        }
        activeMobileNumber = data.mobile;
        mobileForm.classList.add('hidden');
        otpForm.classList.remove('hidden');
        otpSentInfo.textContent = 'Enter 6-digit OTP sent to ' + activeMobileNumber;
        if (data.demo_otp) {
            demoOtpBanner.textContent = 'SMS OTP: ' + data.demo_otp;
            demoOtpBanner.classList.remove('hidden');
        }
        otpInput.focus();
    } catch (err) {
        mobileError.textContent = 'Server connection error.';
    } finally {
        sendOtpBtn.disabled = false;
        sendOtpBtn.textContent = 'Send OTP';
    }
});

otpForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    otpError.textContent = '';
    try {
        const res = await fetch('/api/verify-otp', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ mobile: activeMobileNumber, otp: otpInput.value.trim() })
        });
        const data = await res.json();
        if (!res.ok) {
            otpError.textContent = data.error || 'Invalid OTP.';
            return;
        }
        showAppForUser(data.mobile);
    } catch (err) {
        otpError.textContent = 'Verification failed.';
    }
});

changeNumberBtn.addEventListener('click', () => {
    otpForm.classList.add('hidden');
    mobileForm.classList.remove('hidden');
    otpInput.value = '';
});

logoutBtn.addEventListener('click', async () => {
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    await fetch('/api/logout', { method: 'POST' });
    showLoginScreen();
});

engineSelect.addEventListener('change', async () => {
    const choice = engineSelect.value;

    if (choice === 'dhruvin') {
        externalView.classList.add('hidden');
        dhruvinView.classList.remove('hidden');
        externalFrameHolder.innerHTML = '';
        return;
    }

    if (choice === 'google_web') {
        dhruvinView.classList.add('hidden');
        externalView.classList.remove('hidden');
        externalFrameHolder.innerHTML = '';
        const frameEl = document.createElement('i' + 'frame');
        const googleEmbed = 'https://www.' + 'google' + '.com/webhp?igu=1';
        externalLabel.textContent = 'Google Search (Inside Dhruvin AI)';
        externalPopout.href = 'https://www.' + 'google' + '.com';
        frameEl.src = googleEmbed;
        externalFrameHolder.appendChild(frameEl);
        return;
    }

    if (choice === 'chatgpt_open') {
        engineSelect.value = 'dhruvin';
        const gptUrl = 'https://' + 'chatgpt' + '.com';
        try {
            const res = await fetch('/api/open-chatgpt', { method: 'POST' });
            const data = await res.json();
            if (data.mode === 'browser') {
                window.open(gptUrl, '_blank', 'noopener,noreferrer');
            }
        } catch (e) {
            window.open(gptUrl, '_blank', 'noopener,noreferrer');
        }
    }
});

function getSelectedLanguage() {
    const parts = languageSelect.value.split('|');
    return { langName: parts[0], langCode: parts[1] };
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

newChatBtn.addEventListener('click', () => {
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    currentSessionId = 'chat_' + Date.now();
    engineSelect.value = 'dhruvin';
    externalView.classList.add('hidden');
    dhruvinView.classList.remove('hidden');
    externalFrameHolder.innerHTML = '';
    chatMessages.innerHTML = '<div class="message bot-message">New chat started! All messages are saved automatically.</div>';
    loadSavedSessions();
});

function appendMessage(text, isUser) {
    const msgDiv = document.createElement('div');
    msgDiv.className = 'message ' + (isUser ? 'user-message' : 'bot-message');
    msgDiv.textContent = text;
    chatMessages.appendChild(msgDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    return msgDiv;
}

function attachVideoCard(containerDiv, videoId, videoTitle) {
    const ytDomain = 'www.' + 'youtube' + '.com';
    const imgDomain = 'i.' + 'ytimg' + '.com';
    const videoLink = 'https://' + ytDomain + '/watch?v=' + videoId;
    const thumbUrl = 'https://' + imgDomain + '/vi/' + videoId + '/hqdefault.jpg';
    const embedUrl = 'https://' + ytDomain + '/embed/' + videoId + '?autoplay=1';

    const videoCard = document.createElement('div');
    videoCard.className = 'video-card';

    const titleLink = document.createElement('a');
    titleLink.className = 'video-title';
    titleLink.href = videoLink;
    titleLink.target = '_blank';
    titleLink.rel = 'noopener noreferrer';
    titleLink.textContent = videoTitle || 'Watch on YouTube';
    videoCard.appendChild(titleLink);

    const playerBox = document.createElement('div');
    playerBox.style.cssText = 'position:relative; cursor:pointer;';

    const thumbImg = document.createElement('img');
    thumbImg.src = thumbUrl;
    thumbImg.alt = videoTitle || 'Video';
    thumbImg.style.cssText = 'width:100%; display:block;';
    playerBox.appendChild(thumbImg);

const playBadge = document.createElement('div');
playBadge.textContent = 'Play Video';
playBadge.style.cssText = 'position:absolute; top:50%; left:50%; transform:translate(-50%,-50%); background:rgba(255,0,0,0.9); color:white; padding:12px 20px; border-radius:12px; font-size:1.1rem; font-weight:bold;';
playerBox.appendChild(playBadge);
playerBox.addEventListener('click', () => {
playerBox.innerHTML = '';
const frameEl = document.createElement('i' + 'frame');
frameEl.className = 'video-frame';
frameEl.src = embedUrl;
frameEl.setAttribute('allowfullscreen', 'true');
playerBox.appendChild(frameEl);
});
videoCard.appendChild(playerBox);
containerDiv.appendChild(videoCard);
}
function speakText(text) {
if (!isVoiceReplyEnabled || !('speechSynthesis' in window)) return;
window.speechSynthesis.cancel();
const selected = getSelectedLanguage();
const utterance = new SpeechSynthesisUtterance(text.replace(/[*#_`]/g, ''));
utterance.lang = selected.langCode;
utterance.rate = 1.25;
window.speechSynthesis.speak(utterance);
}
async function sendMessage(messageText) {
if (!messageText.trim()) return;
const selected = getSelectedLanguage();
appendMessage(messageText, true);
userInput.value = '';
const loadingDiv = appendMessage('Thinking...', false);
try {
const response = await fetch('/api/chat', {
method: 'POST',
headers: { 'Content-Type': 'application/json' },
body: JSON.stringify({
message: messageText,
language: selected.langName,
session_id: currentSessionId
})
});
if (response.status === 401) {
showLoginScreen();
return;
}
const data = await response.json();
if (!response.ok) throw new Error(data.error || 'Error ' + response.status);
const finalReply = data.reply || 'No response.';
loadingDiv.textContent = finalReply;
if (data.video && data.video.id) {
attachVideoCard(loadingDiv, data.video.id, data.video.title);
}
chatMessages.scrollTop = chatMessages.scrollHeight;
speakText(finalReply);
loadSavedSessions();
} catch (error) {
loadingDiv.textContent = error.message || 'Error connecting to server.';
}
}
chatForm.addEventListener('submit', (e) => {
e.preventDefault();
sendMessage(userInput.value);
});
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null;
if (SpeechRecognition) {
recognition = new SpeechRecognition();
recognition.lang = getSelectedLanguage().langCode;
recognition.interimResults = false;
voiceBtn.addEventListener('click', () => {
if ('speechSynthesis' in window) window.speechSynthesis.cancel();
recognition.lang = getSelectedLanguage().langCode;
recognition.start();
voiceBtn.classList.add('listening');
userInput.placeholder = 'Listening (' + getSelectedLanguage().langName + ')...';
});
recognition.onresult = (event) => {
const spokenText = event.results[0][0].transcript;
userInput.value = spokenText;
sendMessage(spokenText);
};
recognition.onerror = () => {
voiceBtn.classList.remove('listening');
userInput.placeholder = 'Message Dhruvin AI...';
};
recognition.onend = () => {
voiceBtn.classList.remove('listening');
userInput.placeholder = 'Message Dhruvin AI...';
};
} else {
voiceBtn.style.display = 'none';
}