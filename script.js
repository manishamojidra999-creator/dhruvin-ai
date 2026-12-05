const chatForm = document.getElementById('chat-form');
const userInput = document.getElementById('user-input');
const chatMessages = document.getElementById('chat-messages');
const newChatBtn = document.getElementById('new-chat-btn');
const voiceBtn = document.getElementById('voice-btn');
const ttsToggleBtn = document.getElementById('tts-toggle-btn');
const languageSelect = document.getElementById('language-select');

let isVoiceReplyEnabled = true;

function getSelectedLanguage() {
    const [langName, langCode] = languageSelect.value.split('|');
    return { langName, langCode };
}

languageSelect.addEventListener('change', () => {
    const { langName, langCode } = getSelectedLanguage();
    if (recognition) recognition.lang = langCode;
    userInput.placeholder = `Message Dhruvin AI in ${langName}...`;
});

ttsToggleBtn.addEventListener('click', () => {
    isVoiceReplyEnabled = !isVoiceReplyEnabled;
    ttsToggleBtn.textContent = isVoiceReplyEnabled ? '🔊 Voice On' : '🔇 Voice Off';
    if (!isVoiceReplyEnabled && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel();
    }
});

newChatBtn.addEventListener('click', () => {
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    chatMessages.innerHTML = `
        <div class="message bot-message">
            Hello! I am Dhruvin AI. Choose any language above, type a message, or click the microphone to talk!
        </div>
    `;
});

function appendMessage(text, isUser) {
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${isUser ? 'user-message' : 'bot-message'}`;
    msgDiv.textContent = text;
    chatMessages.appendChild(msgDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    return msgDiv;
}

function speakText(text) {
    if (!isVoiceReplyEnabled || !('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const { langCode } = getSelectedLanguage();
    const cleanText = text.replace(/[*#_`]/g, '');
    const utterance = new SpeechSynthesisUtterance(cleanText);
    utterance.lang = langCode;
    utterance.rate = 1.25;
    window.speechSynthesis.speak(utterance);
}

async function sendMessage(messageText) {
    if (!messageText.trim()) return;

    const { langName } = getSelectedLanguage();

    appendMessage(messageText, true);
    userInput.value = '';

    const loadingDiv = appendMessage('Thinking...', false);

    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message: messageText,
                language: langName
            })
        });

        const data = await response.json();
        if (!response.ok) throw new Error(data.error || `Error ${response.status}`);

        const finalReply = data.reply || 'No response.';
        loadingDiv.textContent = finalReply;

        const ytDomain = 'www.' + 'youtube' + '.com';
        const imgDomain = 'i.' + 'ytimg' + '.com';

        if (data.video && data.video.id) {
            const videoId = data.video.id;
            const videoTitle = data.video.title || 'Watch on YouTube';
            const videoLink = 'https://' + ytDomain + '/watch?v=' + videoId;
            const thumbUrl = 'https://' + imgDomain + '/vi/' + videoId + '/hqdefault.jpg';
            const embedUrl = 'https://' + ytDomain + '/embed/' + videoId + '?autoplay=1';

            const videoCard = document.createElement('div');
            videoCard.className = 'video-card';
            videoCard.innerHTML = `
                <a class="video-title" href="${videoLink}" target="_blank" rel="noopener noreferrer">
                    ▶ ${videoTitle}
                </a>
                <div class="video-player-box" style="position: relative; cursor: pointer;">
                    <img src="${thumbUrl}" alt="${videoTitle}" style="width: 100%; display: block;">
                    <div style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); background: rgba(255, 0, 0, 0.9); color: white; padding: 12px 20px; border-radius: 12px; font-size: 1.1rem; font-weight: bold;">
                        ▶ Play Video
                    </div>
                </div>
            `;

            const playerBox = videoCard.querySelector('.video-player-box');
            playerBox.addEventListener('click', () => {
                playerBox.innerHTML = '';
                const frameEl = document.createElement('i' + 'frame');
                frameEl.className = 'video-frame';
                frameEl.src = embedUrl;
                frameEl.title = videoTitle;
                frameEl.setAttribute('allowfullscreen', 'true');
                playerBox.appendChild(frameEl);
            });

            loadingDiv.appendChild(videoCard);
        }

        chatMessages.scrollTop = chatMessages.scrollHeight;
        speakText(finalReply);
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
        userInput.placeholder = `Listening (${getSelectedLanguage().langName})...`;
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
